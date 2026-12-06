from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import DateTime, String, Text, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.core.config import settings


class Base(DeclarativeBase):
    pass


class PolicyChunkRow(Base):
    """One policy chunk and its vector, stored together in one row."""

    __tablename__ = "policy_chunks"

    chunk_id: Mapped[str] = mapped_column(String, primary_key=True)
    policy_id: Mapped[str] = mapped_column(String, index=True)
    policy_title: Mapped[str] = mapped_column(String)
    policy_version: Mapped[str] = mapped_column(String)
    section_title: Mapped[str] = mapped_column(String)
    text: Mapped[str] = mapped_column(Text)

    embedding: Mapped[list[float]] = mapped_column(Vector(settings.embedding_dimensions))
    embedding_model: Mapped[str] = mapped_column(String)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())