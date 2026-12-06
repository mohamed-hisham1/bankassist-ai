from pathlib import Path

from app.db.session import SessionLocal
from app.rag.embedder import GeminiEmbedder
from app.rag.ingest import ingest_policies
from app.rag.policy_loader import load_policies

POLICY_FOLDER = Path(__file__).resolve().parents[1] / "data" / "policies"


def main() -> None:
    policies = load_policies(POLICY_FOLDER)
    with SessionLocal() as session:
        count = ingest_policies(session, policies, GeminiEmbedder())
    print(f"saved {count} chunks from {len(policies)} policies")


if __name__ == "__main__":
    main()