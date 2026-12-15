"""Shared fixtures: every test gets its own empty SQLite database."""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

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
