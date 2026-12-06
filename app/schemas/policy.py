from datetime import date
from typing import Literal

from pydantic import BaseModel,Field

class PolicyMetadata(BaseModel):
    """The info block at the top of every policy file."""
    policy_id: str = Field(pattern=r"^[A-Z]{2,4}-\d{3}$")
    title: str = Field(min_length=1)
    version: str = Field(min_length=1)
    effective_date: date
    source_type: Literal["synthetic"]

class PolicyChunk(BaseModel):
    """One section of a policy. This is the piece we will search and cite."""

    chunk_id: str
    policy_id: str
    policy_title: str
    policy_version: str
    section_title: str
    text: str = Field(min_length=1)


class Policy(BaseModel):
    metadata: PolicyMetadata
    chunks: list[PolicyChunk]


