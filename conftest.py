import pytest

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.core.config import settings


@pytest.fixture(scope="session")
def test_engine():
    database_url = make_url(settings.database_url)

    # Proteção para impedir testes acidentais no banco de desenvolvimento.
    if (
        database_url.get_backend_name() != "postgresql"
        or database_url.database != "sala_livre_test_db"
    ):
        pytest.fail(
            "Os testes de integração devem utilizar "
            "exclusivamente o banco sala_livre_test_db."
        )

    engine = create_engine(
        settings.database_url,
        pool_pre_ping=True,
    )

    yield engine

    engine.dispose()


@pytest.fixture
def db_session(test_engine):
    connection = test_engine.connect()
    transaction = connection.begin()

    session = Session(
        bind=connection,
        autoflush=False,
        join_transaction_mode="create_savepoint",
    )

    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()
