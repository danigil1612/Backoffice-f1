"""Shared fixtures: every test gets its own empty in-memory database."""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from server.persistence.db import Base
from server.persistence.repositories import UnitOfWork


@pytest.fixture
def unit_of_work_factory():
    engine = create_engine(
        "sqlite://",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    yield lambda: UnitOfWork(session_factory)
    engine.dispose()
