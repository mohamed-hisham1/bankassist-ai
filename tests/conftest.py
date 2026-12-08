import pytest
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.db.models import Base, PolicyChunkRow
from app.db.session import engine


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