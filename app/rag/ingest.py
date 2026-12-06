from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import PolicyChunkRow
from app.rag.embedder import Embedder
from app.rag.embedding_text import build_embedding_text
from app.schemas.policy import Policy


def ingest_policies(session: Session, policies: list[Policy], embedder: Embedder) -> int:
    """Embed policy chunks and upsert them into PostgreSQL, pruning removed chunks."""
    chunks = [chunk for policy in policies for chunk in policy.chunks]
    vectors = embedder.embed_documents([build_embedding_text(c) for c in chunks])

    if len(vectors) != len(chunks):
        raise ValueError(f"expected {len(chunks)} vectors, got {len(vectors)}")
    if any(len(v) != settings.embedding_dimensions for v in vectors):
        raise ValueError(f"every vector must have {settings.embedding_dimensions} numbers")

    for chunk, vector in zip(chunks, vectors):
        session.merge(
            PolicyChunkRow(
                chunk_id=chunk.chunk_id,
                policy_id=chunk.policy_id,
                policy_title=chunk.policy_title,
                policy_version=chunk.policy_version,
                section_title=chunk.section_title,
                text=chunk.text,
                embedding=vector,
                embedding_model=embedder.model_name,
            )
        )

    # Remove stale rows when a section is deleted from a policy file.
    session.execute(delete(PolicyChunkRow).where(PolicyChunkRow.chunk_id.not_in([c.chunk_id for c in chunks])))
    session.commit()
    return len(chunks)