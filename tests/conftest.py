"""Shared fixtures: every test gets its own empty SQLite database."""

from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from security.authority import create_ca, issue_client, issue_server
from server.persistence.db import Base
from server.persistence.repositories import UnitOfWork


@pytest.fixture
def unit_of_work_factory(tmp_path):
    # A file instead of memory: each thread needs its own connection.
    engine = create_engine(f"sqlite:///{(tmp_path / 'test.db').as_posix()}")
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    yield lambda: UnitOfWork(session_factory)
    engine.dispose()


@pytest.fixture(scope="session")
def identities():
    """Credentials shared by all the tests, because RSA keys are slow to create."""
    ca = create_ca("Test CA")
    return SimpleNamespace(
        ca=ca,
        server=issue_server("server", ca),
        client=issue_client("client1", ca),
        other_client=issue_client("client2", ca),
        intruder=issue_client("intruder", create_ca("Test CA")),
    )
