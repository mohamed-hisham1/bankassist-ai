from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.db.models import Base, PolicyChunkRow
from app.db.session import engine
from app.rag.embedder import FakeEmbedder
from app.rag.ingest import ingest_policies
from app.rag.policy_loader import load_policies

POLICY_FOLDER = Path(__file__).resolve().parents[1] / "data" / "policies"


@pytest.fixture
def session():
    try:
        connection = engine.connect()
    except OperationalError:
        pytest.skip("Postgres is not running")
    transaction = connection.begin()  # Roll back all changes after each test.
    with Session(bind=connection, join_transaction_mode="create_savepoint") as s:
        Base.metadata.create_all(connection)
        s.execute(PolicyChunkRow.__table__.delete())
        yield s
    transaction.rollback()
    connection.close()


def count(session) -> int:
    return session.scalar(select(func.count()).select_from(PolicyChunkRow))


def test_ingest_saves_every_chunk(session):
    policies = load_policies(POLICY_FOLDER)
    expected = sum(len(p.chunks) for p in policies)
    assert ingest_policies(session, policies, FakeEmbedder()) == expected
    assert count(session) == expected


def test_ingest_twice_does_not_duplicate(session):
    policies = load_policies(POLICY_FOLDER)
    ingest_policies(session, policies, FakeEmbedder())
    ingest_policies(session, policies, FakeEmbedder())
    assert count(session) == sum(len(p.chunks) for p in policies)


def test_removed_chunk_is_deleted_from_table(session):
    policies = load_policies(POLICY_FOLDER)
    ingest_policies(session, policies, FakeEmbedder())
    policies[0].chunks.pop()
    ingest_policies(session, policies, FakeEmbedder())
    assert count(session) == sum(len(p.chunks) for p in policies)


def test_wrong_vector_size_is_rejected(session):
    policies = load_policies(POLICY_FOLDER)
    with pytest.raises(ValueError):
        ingest_policies(session, policies, FakeEmbedder(dimensions=10))