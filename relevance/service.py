import os
import re
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path
from statistics import median
from time import monotonic

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from relevance.judge import HTTPBackend, Judge, Mock
from relevance.schema import Judgment, Pair, Result

app = FastAPI(title="Search Relevance Evaluator")


def rule(pair: Pair) -> Result:
    started = monotonic()
    query = set(re.findall(r"\w+", pair.query.casefold()))
    title = set(re.findall(r"\w+", pair.title.casefold()))
    overlap = len(query & title) / max(1, len(query))
    accessory = {"case", "cover", "charger", "holder", "replacement", "protector"}
    description = pair.description.casefold()
    if not query:
        label = "I"
    elif overlap >= 0.5 and (title & accessory) - query and "for " in pair.title.casefold():
        label = "C"
    elif overlap == 1:
        label = "E"
    elif overlap >= 0.5:
        label = "S"
    elif pair.query.casefold() in description and (title & accessory) - query:
        label = "C"
    else:
        label = "I"
    return Result(
        judgment=Judgment(label=label, confidence=0.5, rationale=f"Title overlap {overlap:.2f}."),
        latency_ms=(monotonic() - started) * 1000,
        status="ok",
        attempts=1,
        cost_usd=0,
        fingerprint="rule:v1",
    )


def configured_judge(
    provider: str,
    url: str,
    model: str,
    revision: str,
    database: Path,
    rates: tuple[float, float] | None = None,
) -> Judge:
    backend = (
        Mock()
        if provider == "mock"
        else HTTPBackend(provider, url, model, revision, os.getenv("RELEVANCE_API_KEY", ""), rates)
    )
    return Judge(backend, database)


@lru_cache
def service_judge() -> Judge:
    return configured_judge(
        os.getenv("RELEVANCE_PROVIDER", "mock"),
        os.getenv("RELEVANCE_URL", "http://127.0.0.1:11434"),
        os.getenv("RELEVANCE_MODEL", "llama3.2"),
        os.getenv("RELEVANCE_REVISION", ""),
        Path(os.getenv("RELEVANCE_CACHE", "runs/service.sqlite")),
    )


class ReviewRequest(BaseModel):
    pairs: list[Pair] = Field(min_length=1, max_length=50)
    confidence_threshold: float = Field(default=0.7, ge=0, le=1)


def diagnose(pairs: list[Pair], evaluate: Callable[[Pair], Result], threshold: float) -> dict:
    entries, recommendations = [], []
    ranked = []
    for pair in pairs:
        result = evaluate(pair)
        prediction = result.judgment
        rule_prediction = rule(pair).judgment
        reasons = []
        if prediction is None:
            reasons.append("missing_judgment")
        elif prediction.confidence < threshold:
            reasons.append("low_confidence")
        if prediction and rule_prediction and prediction.label != rule_prediction.label:
            reasons.append("baseline_disagreement")
        review = bool(reasons)
        entries.append(
            {
                "id": pair.id,
                "review_required": review,
                "reasons": reasons,
                "result": result,
            }
        )
        missing = [field for field, value in pair.catalogue().items() if not value]
        if missing:
            recommendations.append(
                {
                    "category": "catalogue",
                    "ids": [pair.id],
                    "evidence": {"missing": missing},
                    "action": "Check which missing fields are required for this product type.",
                }
            )
        if review or (prediction and prediction.label in {"I", "S"}):
            recommendations.append(
                {
                    "category": "query_interpretation",
                    "ids": [pair.id],
                    "evidence": {
                        "query": pair.query,
                        "title": pair.title,
                        "judgment": prediction,
                        "status": result.status,
                        "baseline_label": rule_prediction.label if rule_prediction else None,
                    },
                    "action": "Verify intent, variant constraints, and synonym mapping.",
                }
            )
        if pair.rank is not None and prediction and not review:
            ranked.append((pair.rank, pair.id, prediction.label))
    ranked.sort()
    earlier_irrelevant = None
    for rank, pair_id, label in ranked:
        if label == "I" and earlier_irrelevant is None:
            earlier_irrelevant = (rank, pair_id)
        if label == "E" and earlier_irrelevant and rank > earlier_irrelevant[0]:
            recommendations.append(
                {
                    "category": "ranking",
                    "ids": [earlier_irrelevant[1], pair_id],
                    "evidence": {
                        "higher_rank": earlier_irrelevant[0],
                        "lower_rank": rank,
                        "higher_label": "I",
                        "lower_label": "E",
                    },
                    "action": "Verify the inversion in the live ranking trace.",
                }
            )
            break
    return {"entries": entries, "recommendations": recommendations}


@app.post("/evaluate", response_model=Result)
def evaluate_pair(pair: Pair, baseline: bool = False) -> Result:
    return rule(pair) if baseline else service_judge()(pair)


@app.post("/review")
def review_queue(request: ReviewRequest) -> dict:
    pairs = request.pairs
    if len({(pair.query, pair.locale) for pair in pairs}) != 1:
        raise HTTPException(422, "Supply one query and locale per review.")
    if len({pair.id for pair in pairs}) != len(pairs):
        raise HTTPException(422, "Candidate IDs must be unique.")
    return diagnose(pairs, service_judge(), request.confidence_threshold)


class ScoreBaseline:
    """Map a scalar relevance score to the nearest development class median."""

    def __init__(self, kind: str, model: str, revision: str):
        from sentence_transformers import CrossEncoder, SentenceTransformer

        if kind not in {"embedding", "cross"} or not revision:
            raise ValueError("Provide a supported baseline and a pinned revision.")
        self.kind, self.model, self.revision = kind, model, revision
        factory = SentenceTransformer if kind == "embedding" else CrossEncoder
        self.encoder = factory(model, revision=revision, device="cpu", local_files_only=True)
        self.centers: dict[str, float] = {}

    def score(self, pair: Pair) -> float:
        product = " ".join(pair.catalogue().values())
        if self.kind == "cross":
            return float(self.encoder.predict([(pair.query, product)])[0])
        vectors = self.encoder.encode(
            [f"query: {pair.query}", f"passage: {product}"], normalize_embeddings=True
        )
        return float(vectors[0] @ vectors[1])

    def fit(self, examples: list) -> None:
        if any(example.split != "dev" for example in examples):
            raise ValueError("Baseline fitting requires development data.")
        groups = {label: [] for label in "ESCI"}
        for example in examples:
            groups[example.label].append(self.score(example))
        if not all(groups.values()):
            raise ValueError("Baseline fitting requires all relevance classes.")
        self.centers = {label: median(scores) for label, scores in groups.items()}

    def __call__(self, pair: Pair) -> Result:
        started = monotonic()
        value = self.score(pair)
        label = min(self.centers, key=lambda key: abs(self.centers[key] - value))
        return Result(
            status="ok",
            latency_ms=(monotonic() - started) * 1000,
            attempts=1,
            cost_usd=0,
            judgment=Judgment(
                label=label,
                confidence=0.5,
                rationale=f"Score {value:.3f}, closest dev class median.",
            ),
            fingerprint=f"{self.kind}:{self.model}:{self.revision}",
        )
