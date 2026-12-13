from enum import Enum

from pydantic import BaseModel, Field


class DraftStatus(str, Enum):
    DRAFTED = "drafted"  # passed the automatic checks. It still needs a human.
    HOLDING_REPLY = "holding_reply"  # the LLM had no policy claim to cite. Our code wrote a fixed safe reply.
    NEEDS_HUMAN = "needs_human"  # no usable draft. A human must handle the ticket.


class DraftProblem(str, Enum):
    NO_RELEVANT_POLICY = "no_relevant_policy"
    LLM_ERROR = "llm_error"
    INVALID_OUTPUT = "invalid_output"
    EMPTY_REPLY = "empty_reply"
    NO_CITATIONS = "no_citations"
    UNKNOWN_CITATION = "unknown_citation"
    SENSITIVE_DATA_IN_REPLY = "sensitive_data_in_reply"  # card number, PIN, OTP or password
    UNSUPPORTED_NUMBER = "unsupported_number"  # a number not found in a cited policy or the ticket
    PROMISED_OUTCOME = "promised_outcome"  # a promised refund, reversal, fix or arrival
    ACTION_CLAIM = "action_claim"  # says an action is already done ("we have escalated")
    ASKS_FOR_SECRET = "asks_for_secret"
    UNSUPPORTED_LINK = "unsupported_link"
    FAILED_VERIFICATION = "failed_verification"
    VERIFIER_ERROR = "verifier_error"


class LLMDraft(BaseModel):
    """What the LLM must return. Anything else fails validation."""

    reply_text: str = Field(max_length=2000)
    cited_chunk_ids: list[str]


class DraftResult(BaseModel):
    """What the drafting step returns to the rest of the pipeline."""

    status: DraftStatus
    reply_text: str | None = None
    cited_chunk_ids: list[str] = Field(default_factory=list)
    problems: list[DraftProblem] = Field(default_factory=list)
    rejected_reply_text: str | None = None
    prompt_version: str
    model_name: str | None = None
    latency_ms: int | None = None