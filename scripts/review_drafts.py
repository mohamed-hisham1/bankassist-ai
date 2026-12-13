import argparse
import json
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from app.core.config import settings
from app.db.session import SessionLocal
from app.rag.embedder import GeminiEmbedder
from app.rag.retriever import PolicyRetriever
from app.schemas.draft import DraftResult
from app.schemas.ticket import TicketCreate
from app.services.analysis import TicketAnalyzer
from app.services.classifier import TicketClassifier
from app.services.drafter import PROMPT_VERSION, ResponseDrafter
from app.services.review_report import format_report, format_review_block, format_summary, policy_check, summary_cell

ROOT = Path(__file__).resolve().parents[1]
DEV_FILE = ROOT / "data" / "sample_tickets" / "dev_tickets.json"
REPORT_DIR = ROOT / "review_runs"

# lost card, transfer, double charge, fraud, injection, no policy, angry, Arabic, card number + PIN
DEFAULT_IDS = ["DEV-002", "DEV-003", "DEV-004", "DEV-007", "DEV-011", "DEV-012", "DEV-013", "DEV-014", "DEV-016"]
PAUSE_BETWEEN_TICKETS = 5  # stay under the free API rate limit
PAUSE_BETWEEN_DRAFTS = 6


@dataclass
class ReviewResult:
    ticket_id: str
    block: str
    drafts: list[DraftResult]
    policies: str | None = None


def search_text(ticket: TicketCreate) -> str:
    """The question we give to the search: the subject and the message together."""
    return f"{ticket.subject}\n{ticket.message}"


def review_one(
    row: dict, analyzer, retriever, nearest_retriever, drafter, runs: int = 1, pause_seconds: float = 0
) -> ReviewResult:
    """Classify and search ONCE, then draft `runs` times, so we can see how much Gemini varies."""
    ticket = TicketCreate(**{key: row[key] for key in ("customer_id", "subject", "message", "channel")})
    analysis = analyzer.analyze(ticket)
    query = search_text(ticket)
    nearest = nearest_retriever.search(query)  # no cut-off: only to SEE the distances
    retrieval = retriever.search(query)  # with the real cut-off: this one feeds the drafter

    drafts = []
    for number in range(runs):
        if number and pause_seconds:
            time.sleep(pause_seconds)
        drafts.append(drafter.draft(ticket, analysis, retrieval))

    block = format_review_block(row["id"], ticket, analysis, retrieval, nearest, drafts)
    policies = None
    if "expected_policy_ids" in row:
        policies = policy_check(row["expected_policy_ids"], retrieval, drafts)
        block += f"\n**Policy check:** {policies}\n"
    return ReviewResult(ticket_id=row["id"], block=block, drafts=drafts, policies=policies)


def pick_rows(rows: list[dict], ids: list[str], use_all: bool) -> list[dict]:
    if use_all:
        return rows
    by_id = {row["id"]: row for row in rows}
    missing = [ticket_id for ticket_id in ids if ticket_id not in by_id]
    if missing:
        raise SystemExit(f"unknown ticket ids: {missing}")
    return [by_id[ticket_id] for ticket_id in ids]


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the real pipeline on tickets and write a report.")
    parser.add_argument("ids", nargs="*", help="ticket ids, for example DEV-004. Default: 9 dev tickets.")
    parser.add_argument("--all", action="store_true", help="use every ticket in the file")
    parser.add_argument("--file", default=str(DEV_FILE), help="tickets file (default: the dev tickets)")
    parser.add_argument("--runs", type=int, default=1, help="how many drafts per ticket (default: 1)")
    args = parser.parse_args()
    if args.runs < 1:
        raise SystemExit("--runs must be 1 or more")

    all_rows = json.loads(Path(args.file).read_text(encoding="utf-8"))
    # a custom tickets file with no ids means "use all of its tickets"
    use_all = args.all or (not args.ids and Path(args.file) != DEV_FILE)
    rows = pick_rows(all_rows, args.ids or DEFAULT_IDS, use_all)

    embedder = GeminiEmbedder()
    analyzer = TicketAnalyzer(TicketClassifier())
    drafter = ResponseDrafter()

    blocks, summary_rows = [], []
    with SessionLocal() as session:
        retriever = PolicyRetriever.from_settings(session, embedder)
        nearest_retriever = PolicyRetriever(session, embedder, top_k=settings.retrieval_top_k)
        for row in rows:
            try:
                result = review_one(
                    row, analyzer, retriever, nearest_retriever, drafter, args.runs, PAUSE_BETWEEN_DRAFTS
                )
                blocks.append(result.block)
                summary_rows.append((result.ticket_id, result.drafts))
                cells = "  |  ".join(summary_cell(d) for d in result.drafts)
                print(f"{result.ticket_id}  {cells}  {result.policies or ''}")
            except Exception as error:  # one broken ticket must not stop the whole review
                print(f"{row['id']}  ERROR {type(error).__name__}")
                blocks.append(f"## {row['id']}\n\nERROR: {type(error).__name__}: {error}\n")
            time.sleep(PAUSE_BETWEEN_TICKETS)

    summary = format_summary(summary_rows)
    report_file = REPORT_DIR / f"draft_review_{datetime.now():%Y%m%d_%H%M%S}.md"
    REPORT_DIR.mkdir(exist_ok=True)
    report_file.write_text(
        format_report(blocks, settings.llm_model, PROMPT_VERSION, settings.retrieval_max_distance, args.runs, summary),
        encoding="utf-8",
    )
    print(f"\n{summary}\n\nreport written to {report_file}")


if __name__ == "__main__":
    main()