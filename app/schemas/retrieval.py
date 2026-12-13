from enum import Enum

from pydantic import BaseModel, Field

from app.schemas.policy import PolicyChunk


class RetrievalStatus(str, Enum):
    OK = "ok"
    NO_RELEVANT_POLICY = "no_relevant_policy"


class RetrievedChunk(PolicyChunk):
    """A policy chunk found by search, plus how far it is from the question."""

    distance: float


class RetrievalResult(BaseModel):
    """Everything one search returns. Chunks are sorted nearest first."""

    query: str
    status: RetrievalStatus
    chunks: list[RetrievedChunk]
    guardrails: list[PolicyChunk] = Field(default_factory=list)  # added by code, not by search