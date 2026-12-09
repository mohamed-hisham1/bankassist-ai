from pathlib import Path

from app.db.session import SessionLocal
from app.rag.embedder import GeminiEmbedder
from app.rag.eval_cases import load_eval_cases, run_cases
from app.rag.metrics import CaseResult, summarize, threshold_report
from app.rag.policy_loader import load_policies
from app.rag.retriever import PolicyRetriever
from app.core.config import settings

ROOT = Path(__file__).resolve().parents[1]
POLICY_FOLDER = ROOT / "data" / "policies"
EVAL_FILE = ROOT / "data" / "eval" / "retrieval_eval.json"
TOP_K = settings.retrieval_top_k
THRESHOLDS = [round(0.20 + 0.05 * step, 2) for step in range(11)]  # 0.20 ... 0.70


def describe(result: CaseResult) -> str:
    top_id, top_distance = result.ranked[0] if result.ranked else ("-", float("nan"))
    if not result.expected_ids:
        return f"{result.case_id}  no policy expected  nearest={top_id} ({top_distance:.3f})"
    ranks = [i for i, (cid, _) in enumerate(result.ranked, start=1) if cid in result.expected_ids]
    verdict = f"found at rank {ranks[0]}" if ranks else "MISS"
    return f"{result.case_id}  {verdict:<16} nearest={top_id} ({top_distance:.3f})"


def print_summary(title: str, results: list[CaseResult]) -> None:
    summary = summarize(results, k_values=(1, 3, TOP_K))
    parts = [f"{key}={value:.2f}" for key, value in summary.items() if key != "answerable" and value is not None]
    print(f"{title:<8} answerable={summary['answerable']:<3} " + "  ".join(parts))


def main() -> None:
    policies = load_policies(POLICY_FOLDER)
    known_ids = {chunk.chunk_id for policy in policies for chunk in policy.chunks}
    cases = load_eval_cases(EVAL_FILE, known_ids)

    with SessionLocal() as session:
        retriever = PolicyRetriever(session, GeminiEmbedder(), top_k=TOP_K)  # no cut-off
        results = run_cases(retriever, cases, pause_seconds=1.0)

    print("\n--- each question ---")
    for result in results:
        print(describe(result))

    print("\n--- scores (only questions that have an expected answer) ---")
    print_summary("all", results)
    print_summary("english", [r for r in results if r.language == "en"])
    print_summary("arabic", [r for r in results if r.language == "ar"])

    print("\n--- what each cut-off would do ---")
    print("cut-off   good questions kept   no-policy questions rejected")
    for row in threshold_report(results, THRESHOLDS):
        kept = f"{row['answerable_kept']}/{row['answerable_total']}"
        rejected = f"{row['unanswerable_rejected']}/{row['unanswerable_total']}"
        print(f"{row['threshold']:<9} {kept:<21} {rejected}")
    
    
    chosen = threshold_report(results, [settings.retrieval_max_distance])[0]
    print(
        f"\nconfigured cut-off {settings.retrieval_max_distance}: "
        f"kept {chosen['answerable_kept']}/{chosen['answerable_total']} good questions, "
        f"rejected {chosen['unanswerable_rejected']}/{chosen['unanswerable_total']} no-policy questions"
    )

if __name__ == "__main__":
    main()