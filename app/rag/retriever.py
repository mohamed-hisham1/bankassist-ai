from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import PolicyChunkRow
from app.rag.embedder import Embedder
from app.schemas.policy import PolicyChunk
from app.schemas.retrieval import RetrievalResult, RetrievalStatus, RetrievedChunk
from app.services.guardrails import GUARDRAIL_TITLE_STARTS
from app.services.masking import mask_secrets


_IS_GUARDRAIL = or_(
    *(func.lower(PolicyChunkRow.section_title).startswith(start) for start in GUARDRAIL_TITLE_STARTS)
)


class PolicyRetriever:
    """Finds the policy chunks closest to a question."""

    def __init__(
        self,
        session: Session,
        embedder: Embedder,
        top_k: int = 4,
        max_distance: float | None = None,
    ):
        if top_k < 1:
            raise ValueError("top_k must be at least 1")
        self._session = session
        self._embedder = embedder
        self._top_k = top_k
        # None means "no cut-off yet". We pick a real number from the eval, not by guessing.
        self._max_distance = max_distance


        
    @classmethod
    def from_settings(cls, session: Session, embedder: Embedder) -> "PolicyRetriever":
        """The retriever as the real pipeline should use it: top-K and cut-off from config."""
        return cls(
            session,
            embedder,
            top_k=settings.retrieval_top_k,
            max_distance=settings.retrieval_max_distance,
        )

    
    def search(self, query: str) -> RetrievalResult:
        if not query.strip():
            raise ValueError("query must not be blank")

        query = mask_secrets(query)  # the embedding service never sees card numbers or PINs
        vector = self._embedder.embed_query(query)
        if len(vector) != settings.embedding_dimensions:
            raise ValueError(f"query vector must have {settings.embedding_dimensions} numbers")

        distance = PolicyChunkRow.embedding.cosine_distance(vector).label("distance")
        statement = (
            select(PolicyChunkRow, distance)
            .where(~_IS_GUARDRAIL)  # guardrails must not take search slots
            .order_by(distance)
            .limit(self._top_k)
        )

        chunks = [
            RetrievedChunk(
                chunk_id=row.chunk_id,
                policy_id=row.policy_id,
                policy_title=row.policy_title,
                policy_version=row.policy_version,
                section_title=row.section_title,
                text=row.text,
                distance=max(0.0, float(dist)),  # rounding can give -0.0000001
            )
            for row, dist in self._session.execute(statement).all()
        ]

        if self._max_distance is not None:
            chunks = [c for c in chunks if c.distance <= self._max_distance]

        status = RetrievalStatus.OK if chunks else RetrievalStatus.NO_RELEVANT_POLICY
        guardrails = self._guardrails() if chunks else []
        return RetrievalResult(query=query, status=status, chunks=chunks, guardrails=guardrails)

    def _guardrails(self) -> list[PolicyChunk]:
        rows = self._session.scalars(
            select(PolicyChunkRow).where(_IS_GUARDRAIL).order_by(PolicyChunkRow.chunk_id)
        )
        return [
            PolicyChunk(
                chunk_id=row.chunk_id,
                policy_id=row.policy_id,
                policy_title=row.policy_title,
                policy_version=row.policy_version,
                section_title=row.section_title,
                text=row.text,
            )
            for row in rows
        ]