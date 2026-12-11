from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class Label(StrEnum):
    EXACT = "E"
    SUBSTITUTE = "S"
    COMPLEMENT = "C"
    IRRELEVANT = "I"


class Pair(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    id: str = Field(min_length=1, max_length=128)
    query: str = Field(min_length=1, max_length=512)
    locale: str = Field(min_length=1, max_length=32)
    title: str = Field(max_length=1024)
    description: str = Field(default="", max_length=4096)
    bullets: str = Field(default="", max_length=2048)
    brand: str = Field(default="", max_length=256)
    color: str = Field(default="", max_length=256)
    rank: int | None = Field(default=None, ge=1)

    def catalogue(self) -> dict:
        return self.model_dump(exclude={"id", "query", "locale", "rank"})


class Example(Pair):
    label: Label
    split: str


class Judgment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: Label
    confidence: float = Field(ge=0, le=1, strict=True)
    rationale: str = Field(min_length=1, max_length=1000)


class Result(BaseModel):
    judgment: Judgment | None = None
    status: str
    latency_ms: float
    invalid_outputs: int = 0
    attempts: int = 0
    cached: bool = False
    cost_usd: float | None = None
    fingerprint: str = ""
