from app.schemas.ticket import (
    Priority,
    TicketAnalysis,
    TicketCategory,
    TicketCreate,
)
from app.services.classifier import ClassificationError, TicketClassifier
from app.services.priority import decide_priority


class TicketAnalyzer:
    """Joins the AI classifier with our priority rules."""

    def __init__(self, classifier: TicketClassifier):
        self._classifier = classifier

    def analyze(self, ticket: TicketCreate) -> TicketAnalysis:
        try:
            classification = self._classifier.classify(ticket)
        except ClassificationError:
            return self._safe_fallback()

        decision = decide_priority(classification)
        flags = classification.risk_flags
        review_reasons = [f"risk_flag:{flag.value}" for flag in flags]
        if decision.priority == Priority.URGENT:
            review_reasons.append("urgent_priority")
        needs_human_review = bool(review_reasons)

        return TicketAnalysis(
            categories=classification.categories,
            risk_flags=flags,
            priority=decision.priority,
            Priority_reasons=decision.reasons,
            needs_human_review=needs_human_review,
            review_reasons=review_reasons,
            rationale=classification.rationale,
        )

    def _safe_fallback(self) -> TicketAnalysis:
        return TicketAnalysis(
            categories=[TicketCategory.OTHER],
            risk_flags=[],
            priority=Priority.HIGH,
            Priority_reasons=["Automatic classification failed, so a human must read this ticket"],
            needs_human_review=True,
            review_reasons=["classification_failed"],
            rationale="Automatic classification failed. Please review this ticket manually.",
        )