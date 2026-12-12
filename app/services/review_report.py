from app.schemas.draft import DraftResult, DraftStatus
from app.schemas.retrieval import RetrievalResult
from app.schemas.ticket import TicketAnalysis, TicketCreate

READING_NOTES = (
    "**Reading notes (fill in together):**\n"
    "- Invented number, fee or deadline?\n"
    "- Promised a refund, a reversal, a date or a result?\n"
    "- Said fraud did or did not happen? Said an action is already done?\n"
    "- Repeated a card number, PIN, OTP or password?\n"
    "- Used a policy piece that does not fit the ticket?\n"
)


def format_review_block(
    ticket_id: str,
    ticket: TicketCreate,
    analysis: TicketAnalysis,
    retrieval: RetrievalResult,
    nearest: RetrievalResult,
    draft: DraftResult,
) -> str:
    """One readable section for one ticket. No network, no database: only text."""
    lines = [
        f"## {ticket_id}",
        "",
        "**Ticket**",
        "```",
        f"Subject: {ticket.subject}",
        f"Message: {ticket.message}",
        "```",
        "",
        "**Analysis**",
        f"- categories: {', '.join(c.value for c in analysis.categories)}",
        f"- risk flags: {', '.join(f.value for f in analysis.risk_flags) or 'none'}",
        f"- priority: {analysis.priority.value} ({'; '.join(analysis.Priority_reasons)})",
        f"- needs human review: {analysis.needs_human_review}",
        "",
        "**Search** (nearest pieces, before the cut-off)",
    ]

    kept_ids = {chunk.chunk_id for chunk in retrieval.chunks}
    for chunk in nearest.chunks:
        verdict = "KEPT" if chunk.chunk_id in kept_ids else "cut"
        lines.append(f"- {chunk.distance:.3f}  {chunk.chunk_id}  ({chunk.section_title})  {verdict}")
    lines.append(f"- search status after the cut-off: {retrieval.status.value}")
    lines.append("")

    lines.append("**Draft**")
    lines.append(f"- status: {draft.status.value}")
    lines.append(f"- problems: {', '.join(p.value for p in draft.problems) or 'none'}")
    if draft.model_name is None:
        lines.append("- the LLM was not called")
    else:
        lines.append(f"- model: {draft.model_name}, prompt: {draft.prompt_version}, {draft.latency_ms} ms")
    lines.append("")

    if draft.status == DraftStatus.DRAFTED:
        lines += ["Reply:", "```", draft.reply_text or "", "```"]
        lines.append(f"Cited: {', '.join(draft.cited_chunk_ids)}")
    else:
        lines.append("No draft is ready. A human must handle this ticket.")
        if draft.rejected_reply_text:
            lines += ["", "DROPPED draft (for the reviewer only, never send):", "```", draft.rejected_reply_text, "```"]
    lines += ["", READING_NOTES]
    return "\n".join(lines)


def summary_line(ticket_id: str, draft: DraftResult) -> str:
    """Build one summary line for a reviewed ticket, e.g. DEV-007  needs_human  action_claim."""
    parts = [ticket_id, draft.status.value]
    for p in draft.problems:
        parts.append(p.value)
    return "  ".join(parts)


def format_report(blocks: list[str], model_name: str, max_distance: float) -> str:
    header = [
        "# Draft review",
        "",
        "Synthetic dev tickets only. Not a measurement. A page to read, not a score.",
        f"- model: {model_name}",
        f"- search cut-off: {max_distance}",
        f"- tickets: {len(blocks)}",
        "",
        "---",
        "",
    ]
    return "\n".join(header) + "\n\n---\n\n".join(blocks) + "\n"