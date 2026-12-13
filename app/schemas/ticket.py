from enum import Enum
from pydantic import BaseModel,Field

class TicketCategory(str, Enum):
    CARD_PROBLEMS = "card_problems"
    TRANSFER_PROBLEMS = "transfer_problems"
    SUSPICIOUS_ACTIVITY = "suspicious_activity"
    OTHER = "other"

class Priority(str, Enum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"

class Channel(str, Enum):
    EMAIL = "email"
    CHAT = "chat"
    PHONE = "phone"
    BRANCH = "branch"

class RiskFlag(str,Enum):
    SUSPECTED_FRAUD = "suspected_fraud"
    LOST_OR_STOLEN_CARD = "lost_or_stolen_card"
    PROMPT_INJECTION_ATTEMPT = "prompt_injection_attempt"
    SENSITIVE_DATA_IN_MESSAGE = "sensitive_data_in_message"
    MISSING_INFORMATION = "missing_information"
    ESCALATION_REQUESTED = "escalation_requested"

class TicketCreate(BaseModel):
    """what the API accepts.Treated as untrusted input."""

    customer_id: str = Field(min_length=1,max_length=64)
    subject:str =Field(min_length = 1,max_length=64)
    message:str = Field(min_length=1,max_length=5000)
    channel:Channel


class TicketClassification(BaseModel):
    """what the LLm must return.Anything outside the enums fails validation."""
    categories:list[TicketCategory] = Field(min_length=1)
    suggested_priority:Priority
    risk_flags:list[RiskFlag] = Field(default_factory=list)
    is_informational_only: bool = False
    rationale:str = Field(max_length=500)



class TicketAnalysis(BaseModel):
    """What the analyze endpoint returns to the support employee."""

    categories: list[TicketCategory]
    risk_flags: list[RiskFlag]
    priority: Priority
    Priority_reasons: list[str]
    needs_human_review: bool
    review_reasons: list[str]
    rationale: str 

