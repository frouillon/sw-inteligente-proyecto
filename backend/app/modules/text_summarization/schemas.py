"""Esquemas del módulo de resumen abstractivo."""

from pydantic import BaseModel, Field, field_validator


class SummarizeDefaults(BaseModel):
    max_length: int
    min_length: int
    num_beams: int
    chunk_max_words: int


class StatusResponse(BaseModel):
    module: str
    model_name: str
    model_loaded: bool
    device: str
    supports_reference_rouge: bool
    max_input_chars: int
    max_input_words: int
    defaults: SummarizeDefaults


class SummarizeRequest(BaseModel):
    text: str = Field(min_length=1)
    reference_summary: str | None = None
    max_length: int = Field(default=80, ge=30, le=200)
    min_length: int = Field(default=25, ge=10, le=120)
    num_beams: int = Field(default=4, ge=1, le=8)
    chunk_max_words: int = Field(default=220, ge=80, le=450)

    @field_validator("text")
    @classmethod
    def validate_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("El texto es obligatorio.")
        return cleaned

    @field_validator("reference_summary")
    @classmethod
    def normalize_reference(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("min_length")
    @classmethod
    def validate_min_length(cls, value: int, info) -> int:
        max_length = info.data.get("max_length")
        if max_length is not None and value >= max_length:
            raise ValueError("min_length debe ser menor que max_length.")
        return value


class SummaryStats(BaseModel):
    original_chars: int
    original_words: int
    original_sentences: int
    summary_words: int
    compression_pct: float
    chunks: int
    elapsed_seconds: float


class RougeScores(BaseModel):
    rouge1: float
    rouge2: float
    rougeL: float


class SummarizeResponse(BaseModel):
    summary: str
    model_name: str
    device: str
    stats: SummaryStats
    rouge: RougeScores | None = None
    warnings: list[str] = []
