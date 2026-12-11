# LLM Search Relevance Evaluator

Compare e-commerce relevance judgments against Amazon ESCI annotations, stress-test local judges,
and send weak or conflicting judgments to a human reviewer. Labels are Exact (E), Substitute (S),
Complement (C), and Irrelevant (I).

## Quick start

```sh
uv sync --locked --extra data --python 3.12
uv run --no-sync ruff check
uv run --no-sync pytest -q
uv run --no-sync python -m relevance.benchmark configs/smoke.json \
  tests/fixtures/dev.jsonl tests/fixtures/test.jsonl runs/smoke
uv run --no-sync uvicorn relevance.service:app --host 127.0.0.1
```

Open [the API UI](http://127.0.0.1:8000/docs). Submit a pair to `POST /evaluate` using `id`,
`query`, `locale`, and `title`. Optional fields are `description`, `bullets`, `brand`, `color`,
and `rank`. Set `?baseline=true` to run the rule baseline. The service defaults to deterministic
mock inference. To try the diagnostic agent, use `POST /review` with `pairs` and an optional
`confidence_threshold`. Supply candidates from one query and locale and use real rank positions
if available. The response includes candidate-level review flags, evidence, and suggested checks.

```sh
curl -fsS http://127.0.0.1:8000/review -H 'Content-Type: application/json' -d '{
  "pairs": [
    {"id":"p1","query":"blue mug","locale":"us","title":"shoes","rank":1},
    {"id":"p2","query":"blue mug","locale":"us","title":"blue mug","rank":2}
  ]
}'
```

Use a local Ollama model by setting `RELEVANCE_PROVIDER=ollama`, `RELEVANCE_URL`,
`RELEVANCE_MODEL`, and `RELEVANCE_REVISION` before starting the service. An optional
OpenAI-compatible `RELEVANCE_PROVIDER=openai` expects a configured base URL ending in
`/v1` when the endpoint uses that prefix. Supply a secret via `RELEVANCE_API_KEY` only if required.
Use endpoints you authorize to receive the full pair payload. API access is optional and mock
and Ollama requests incur zero provider charges. Local electricity is excluded from cost estimates.

## Architecture

```mermaid
flowchart LR
    ESCI[ESCI examples and catalogue] --> Sampler[Hash verification and stratified sampling]
    Sampler --> Dev[Query-disjoint development]
    Sampler --> Eval[Pilot or official test]
    Dev --> Runner[Benchmark runner]
    Eval --> Runner
    API[FastAPI] --> Judge[Judge and response validation]
    API --> Agent[Diagnostic agent]
    Agent --> Judge
    Agent --> Review[Human review JSON and API UI]
    Runner --> Baselines[Rules, embedding and cross-encoder]
    Runner --> Judge
    Judge --> Backend[Mock, Ollama or compatible endpoint]
    Judge --> Audit[SQLite response cache and audit]
    Runner --> Report[Metrics, predictions and SVGs]
```

Prompts live in `relevance/prompts`. Query and catalogue fields are serialized as user JSON.
The evaluator instructions occupy a separate system message and the model has no tools.
Schema validation controls response shape. A model can still produce an incorrect label or
unsupported rationale, which remains a human-review concern. The diagnostic agent uses observed
field availability, predictions, and supplied positions. It returns recommendations for review.
ESCI examples carry no production position in this implementation, so ESCI benchmark runs
cannot establish live ranking inversions.

## ESCI benchmark

Amazon publishes the [Shopping Queries Dataset](https://github.com/amazon-science/esci-data)
under [Apache 2.0](https://github.com/amazon-science/esci-data/blob/main/LICENSE). The builder
verifies the Git LFS SHA-256 digests for revision `7916cdf6ab75a462e77f20ab40428a10923998d5`.
Keep parquet files and generated examples in ignored `data/`. The examples file is 51.3 MB
and the catalogue is 1.11 GB. DuckDB uses two threads, a 1 GB managed-memory budget, and a
3 GB temporary spill cap. The resumable range downloader may keep one extra catalogue-sized
copy of its staging chunks.

```sh
mkdir -p data/raw
revision=7916cdf6ab75a462e77f20ab40428a10923998d5
source_url="https://media.githubusercontent.com/media/amazon-science/esci-data/$revision/shopping_queries_dataset"
curl -fL "$source_url/shopping_queries_dataset_examples.parquet" \
  -o data/raw/shopping_queries_dataset_examples.parquet
uv run --no-sync python -m scripts.fetch_catalogue data/raw
uv run --no-sync python -m relevance.dataset data/raw data/pilot --pilot --per-cell 1
```

The builder excludes all normalized official test queries from development and pilot. A
deterministic normalized-query hash reserves one quarter of eligible training query groups for
the pilot. Sampling uses a seeded stable hash of example IDs within each split, locale and label.
The final evaluation uses the official test split with the same development pool. Keep final
annotations outside prompt selection, confidence operating-point selection and baseline fitting.
Balanced sampling gives equal representation to the three locales and four labels.
These results describe a balanced benchmark and cannot estimate retail traffic prevalence.

Start Ollama locally. The checked-in configuration uses loopback port 11485 to isolate the
pilot. Match the configured model revision against `/api/tags` before benchmarking.

```sh
OLLAMA_HOST=127.0.0.1:11485 OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1 ollama serve
```

In a second terminal, install the pinned neural extra and stage only the two needed
checkpoints and tokenizer files using the Hugging Face shared cache. The evaluated runner
loads checkpoints locally, on CPU, and runs sequentially.

```sh
uv sync --locked --extra data --extra neural --python 3.12
uv run --no-sync python -m scripts.prefetch_models configs/esci-pilot.json
uv run --no-sync python -m relevance.benchmark configs/esci-pilot.json \
  data/pilot/dev.jsonl data/pilot/pilot.jsonl runs/esci-pilot
```

Run smaller configurations by selecting experiment IDs in a copy of the JSON. For a held-out
run, remove the sampler's `--pilot` flag, set `evaluation_split` to `test`, keep the frozen
model and prompt settings, and point the benchmark at the new `dev.jsonl` and `test.jsonl`.

| ID | Experiment |
| --- | --- |
| A | Unicode lexical overlap and accessory heuristics |
| B | Multilingual E5 cosine similarity with nearest development class median |
| C | mMARCO multilingual cross-encoder with nearest development class median |
| D | Zero-shot JSON prompting |
| E | Few-shot with one disjoint development example per ESCI class |
| F | Explicit reasoning rubric and provider-constrained structured output |
| G | Confidence threshold applied to the same F judgments |
| H | Paired prompt, listing presentation, description, attribute, and injection perturbations |

The scalar retrieval baselines compress multiple notions of relevance into one score. This
particularly limits separation of substitutes and complements. Both use development labels
for the score-to-class mapping. H compares candidate position against a two-listing control
with the same target and distractor. Locale slices compare groups across English, Spanish and
Japanese marketplaces. Query characteristics and catalogue coverage vary across groups, so
locale comparisons alone cannot isolate language as a cause.

Each run writes `report.json`, `predictions.json`, calibration, coverage-risk and confusion
SVGs, and a SQLite cache and audit trail. The reports include per-class and locale results,
Cohen's kappa, failure and invalid-attempt rates, total provider cost where available, and
latency. Missing predictions count against unconditional scores. Selective accuracy reports
accuracy over covered examples. Confidence is the model's self-assessment. Calibration bins
score underlying valid judgments before abstention. Cached requests record cache retrieval
latency and incur zero incremental provider cost. Start a fresh output directory for a
comparable inference latency run. The same F measurements appear in G and H as controls and
should not be summed for total cost.

See [milestones](docs/plan.md), [compute notes](docs/compute.md), and
[interview preparation](docs/interview.md).
