from pydantic import BaseModel

from app.schemas.ticket import Priority, RiskFlag, TicketCategory, TicketClassification

# str-Enums compare alphabetically ("high" < "low" < "normal" < "urgent"), so we rank explicitly.
_RANK = {Priority.LOW: 0, Priority.NORMAL: 1, Priority.HIGH: 2, Priority.URGENT: 3}


class PriorityDecision(BaseModel):
    priority: Priority
    reasons: list[str]


def decide_priority(classification: TicketClassification) -> PriorityDecision:
    """Final priority from explicit rules. suggested_priority is deliberately never read."""
    categories = set(classification.categories)
    flags = set(classification.risk_flags)

    floors = []

    if RiskFlag.SUSPECTED_FRAUD in flags or TicketCategory.SUSPICIOUS_ACTIVITY in categories:
        floors.append((Priority.URGENT, "possible fraud"))

    if RiskFlag.LOST_OR_STOLEN_CARD in flags:
        floors.append((Priority.URGENT, "card lost or stolen"))

    if RiskFlag.ESCALATION_REQUESTED in flags:
        floors.append((Priority.HIGH, "customer asked for escalation or mentioned legal action"))

    if not floors:
        if classification.is_informational_only and not flags:
            floors.append((Priority.LOW, "informational question only"))
        else:
            floors.append((Priority.NORMAL, "default priority"))

    top = max(_RANK[p] for p, _ in floors)
    priority = next(p for p, _ in floors if _RANK[p] == top)
    reasons = [why for p, why in floors if _RANK[p] == top]
    return PriorityDecision(priority=priority, reasons=reasons)