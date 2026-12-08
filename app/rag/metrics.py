from dataclasses import dataclass


@dataclass(frozen=True)
class CaseResult:
    """What the retriever returned for one eval question."""

    case_id: str
    language: str
    expected_ids: list[str]  # empty list = no policy covers this question
    ranked: list[tuple[str, float]]  # (chunk_id, distance), nearest first


def recall_at_k(ranked_ids: list[str], expected_ids: list[str], k: int) -> float:
    """What share of the expected chunks appear in the first k results."""
    expected = set(expected_ids)
    if not expected:
        raise ValueError("recall needs at least one expected chunk")
    if k < 1:
        raise ValueError("k must be at least 1")
    return len(set(ranked_ids[:k]) & expected) / len(expected)


def reciprocal_rank(ranked_ids: list[str], expected_ids: list[str]) -> float:
    """1 / position of the first expected chunk. 0 if none was found."""
    expected = set(expected_ids)
    for position, chunk_id in enumerate(ranked_ids, start=1):
        if chunk_id in expected:
            return 1 / position
    return 0.0


def summarize(results: list[CaseResult], k_values: tuple[int, ...] = (1, 3, 4)) -> dict:
    """Average Recall@k and MRR over the questions that have an expected answer."""
    answerable = [r for r in results if r.expected_ids]
    summary: dict = {"answerable": len(answerable)}
    for k in k_values:
        summary[f"recall@{k}"] = _average(
            [recall_at_k([c for c, _ in r.ranked], r.expected_ids, k) for r in answerable]
        )
    summary["mrr"] = _average(
        [reciprocal_rank([c for c, _ in r.ranked], r.expected_ids) for r in answerable]
    )
    return summary


def threshold_report(results: list[CaseResult], thresholds: list[float]) -> list[dict]:
    """For each possible cut-off, count what we keep and what we reject.

    answerable question  -> good if an expected chunk is within the cut-off
    unanswerable question -> good if nothing is within the cut-off
    """
    answerable = [r for r in results if r.expected_ids]
    unanswerable = [r for r in results if not r.expected_ids]
    rows = []
    for threshold in thresholds:
        kept = 0
        for r in answerable:
            best = _best_expected_distance(r)
            if best is not None and best <= threshold:
                kept += 1
        rejected = sum(1 for r in unanswerable if not r.ranked or r.ranked[0][1] > threshold)
        rows.append(
            {
                "threshold": threshold,
                "answerable_kept": kept,
                "answerable_total": len(answerable),
                "unanswerable_rejected": rejected,
                "unanswerable_total": len(unanswerable),
            }
        )
    return rows


def _best_expected_distance(result: CaseResult) -> float | None:
    distances = [d for chunk_id, d in result.ranked if chunk_id in set(result.expected_ids)]
    return min(distances) if distances else None


def _average(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None