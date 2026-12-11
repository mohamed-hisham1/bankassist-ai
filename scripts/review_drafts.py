import argparse
import json
import time
from pathlib import Path

from app.core.config import settings
from app.db.session import SessionLocal
from app.rag.embedder import GeminiEmbedder
from app.rag.retriever import PolicyRetriever
from app.schemas.ticket import TicketCreate
from app.services.analysis import TicketAnalyzer
from app.services.classifier import TicketClassifier
from app.services.drafter import ResponseDrafter
from app.services.review_report import format_report, format_review_block

ROOT = Path(__file__).resolve().parents[1]
DEV_FILE = ROOT / "data" / "sample_tickets" / "dev_tickets.json"
REPORT_FILE = ROOT / "review_runs" / "draft_review.md"

# lost card, transfer, double charge, fraud, injection, no policy, angry, Arabic, card number + PIN
DEFAULT_IDS = ["DEV-002", "DEV-003", "DEV-004", "DEV-007", "DEV-011", "DEV-012", "DEV-013", "DEV-014", "DEV-016"]
PAUSE_SECONDS = 5  # stay under the free API rate limit


def search_text(ticket: TicketCreate) -> str:
    """The question we give to the search: the subject and the message together."""
    return f"{ticket.subject}\n{ticket.message}"


def review_one(row: dict, analyzer, retriever, nearest_retriever, drafter) -> str:
    """Run classify -> search -> draft for one dev ticket. Returns the report section."""
    ticket = TicketCreate(**{key: row[key] for key in ("customer_id", "subject", "message", "channel")})
    analysis = analyzer.analyze(ticket)
    query = search_text(ticket)
    nearest = nearest_retriever.search(query)  # no cut-off: only to SEE the distances
    retrieval = retriever.search(query)  # with the real cut-off: this one feeds the drafter
    draft = drafter.draft(ticket, analysis, retrieval)
    return format_review_block(row["id"], ticket, analysis, retrieval, nearest, draft)


def pick_rows(rows: list[dict], ids: list[str], use_all: bool) -> list[dict]:
    if use_all:
        return rows
    by_id = {row["id"]: row for row in rows}
    missing = [ticket_id for ticket_id in ids if ticket_id not in by_id]
    if missing:
        raise SystemExit(f"unknown ticket ids: {missing}")
    return [by_id[ticket_id] for ticket_id in ids]


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the real pipeline on dev tickets and write a report.")
    parser.add_argument("ids", nargs="*", help="dev ticket ids, for example DEV-004. Default: 9 tickets.")
    parser.add_argument("--all", action="store_true", help="use all dev tickets")
    args = parser.parse_args()

    rows = pick_rows(json.loads(DEV_FILE.read_text(encoding="utf-8")), args.ids or DEFAULT_IDS, args.all)

    embedder = GeminiEmbedder()
    analyzer = TicketAnalyzer(TicketClassifier())
    drafter = ResponseDrafter()

    blocks = []
    with SessionLocal() as session:
        retriever = PolicyRetriever.from_settings(session, embedder)
        nearest_retriever = PolicyRetriever(session, embedder, top_k=settings.retrieval_top_k)
        for row in rows:
            try:
                blocks.append(review_one(row, analyzer, retriever, nearest_retriever, drafter))
                print(f"{row['id']}  done")
            except Exception as error:  # one broken ticket must not stop the whole review
                print(f"{row['id']}  ERROR {type(error).__name__}")
                blocks.append(f"## {row['id']}\n\nERROR: {type(error).__name__}: {error}\n")
            time.sleep(PAUSE_SECONDS)

    REPORT_FILE.parent.mkdir(exist_ok=True)
    REPORT_FILE.write_text(
        format_report(blocks, settings.llm_model, settings.retrieval_max_distance), encoding="utf-8"
    )
    print(f"\nreport written to {REPORT_FILE}")


if __name__ == "__main__":
    main()