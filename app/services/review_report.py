from collections import Counter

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


def policy_check(expected: list[str], retrieval: RetrievalResult, drafts: list[DraftResult]) -> str:
    """Did search find the expected policies, and did the drafts cite them?"""
    found = {chunk.policy_id for chunk in retrieval.chunks}
    if not expected:  # no policy covers the ticket, so search should return nothing
        return "search=OK (no policy)" if not found else f"search=MISS (got {sorted(found)})"
    search = "OK" if set(expected) <= found else "MISS"
    drafted = [d for d in drafts if d.status == DraftStatus.DRAFTED]
    right = sum(set(expected) <= {c.rsplit("-S", 1)[0] for c in d.cited_chunk_ids} for d in drafted)
    return f"search={search} cited={right}/{len(drafted)}"


def summary_cell(draft: DraftResult) -> str:
    """One short word for one draft: 'drafted', 'holding(problem)' or 'needs_human(problem+problem)'."""
    if draft.status == DraftStatus.DRAFTED:
        return "drafted"
    word = "holding" if draft.status == DraftStatus.HOLDING_REPLY else "needs_human"
    return word + "(" + "+".join(problem.value for problem in draft.problems) + ")"


def format_summary(rows: list[tuple[str, list[DraftResult]]]) -> str:
    """A small table: one line per ticket, one cell per run. Then the totals.

    Totals count only drafts where the LLM was really called (no-policy tickets skip the LLM).
    """
    lines = [f"{ticket_id}  " + "  |  ".join(summary_cell(draft) for draft in drafts) for ticket_id, drafts in rows]
    called = [draft for _, drafts in rows for draft in drafts if draft.model_name is not None]
    passed = sum(1 for draft in called if draft.status == DraftStatus.DRAFTED)
    holding = sum(1 for draft in called if draft.status == DraftStatus.HOLDING_REPLY)
    problems = Counter(problem.value for draft in called for problem in draft.problems)

    lines += [
        "",
        f"LLM drafts: {len(called)}   passed the checks: {passed}   "
        f"holding reply: {holding}   dropped: {len(called) - passed - holding}",
    ]
    if problems:
        lines.append("problems: " + ", ".join(f"{name} x{count}" for name, count in problems.most_common()))
    return "\n".join(lines)


def _format_draft(draft: DraftResult, title: str) -> list[str]:
    lines = [f"**{title}**", f"- status: {draft.status.value}"]
    lines.append(f"- problems: {', '.join(p.value for p in draft.problems) or 'none'}")
    if draft.model_name is None:
        lines.append("- the LLM was not called")
    else:
        lines.append(f"- model: {draft.model_name}, prompt: {draft.prompt_version}, {draft.latency_ms} ms")
    lines.append("")

    if draft.status == DraftStatus.DRAFTED:
        lines += ["Reply:", "```", draft.reply_text or "", "```"]
        lines.append(f"Cited: {', '.join(draft.cited_chunk_ids)}")
    elif draft.status == DraftStatus.HOLDING_REPLY:
        lines += ["Holding reply (written by our code, not by Gemini):", "```", draft.reply_text or "", "```"]
        if draft.rejected_reply_text:
            lines += ["", "Gemini's own text, not used (for the reviewer only):", "```", draft.rejected_reply_text, "```"]
    else:
        lines.append("No draft is ready. A human must handle this ticket.")
        if draft.rejected_reply_text:
            lines += ["", "DROPPED draft (for the reviewer only, never send):", "```", draft.rejected_reply_text, "```"]
    lines.append("")
    return lines


def format_review_block(
    ticket_id: str,
    ticket: TicketCreate,
    analysis: TicketAnalysis,
    retrieval: RetrievalResult,
    nearest: RetrievalResult,
    drafts: list[DraftResult],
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

    for number, draft in enumerate(drafts, start=1):
        title = "Draft" if len(drafts) == 1 else f"Draft, run {number} of {len(drafts)}"
        lines += _format_draft(draft, title)

    lines.append(READING_NOTES)
    return "\n".join(lines)


def format_report(
    blocks: list[str], model_name: str, prompt_version: str, max_distance: float, runs: int, summary: str
) -> str:
    header = [
        "# Draft review",
        "",
        "Synthetic tickets only. Not a measurement. A page to read, not a score.",
        f"- model: {model_name}",
        f"- prompt: {prompt_version}",
        f"- search cut-off: {max_distance}",
        f"- tickets: {len(blocks)}",
        f"- drafts per ticket: {runs}",
        "",
        "## Summary",
        "```",
        summary,
        "```",
        "",
        "---",
        "",
    ]
    return "\n".join(header) + "\n\n---\n\n".join(blocks) + "\n"