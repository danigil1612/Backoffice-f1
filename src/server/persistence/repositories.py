"""Repositories and Unit of Work: the only code that talks to the database."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Generic, Self, TypeVar

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from domain.errors import ConflictError

from .abstract_repository import AbstractRepository
from .db import Base, SessionLocal
from .models import Car, Driver, Race, RaceResult, Track, Tyre, TyreUsage

T = TypeVar("T", bound=Base)


class SqlAlchemyRepository(AbstractRepository[T, int], Generic[T]):
    """CRUD operations shared by every repository."""

    model: type[T]

    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, entity: T) -> T:
        self.session.add(entity)
        self.session.flush()
        return entity

    def update(self, entity: T) -> T:
        merged = self.session.merge(entity)
        self.session.flush()
        return merged

    def get(self, entity_id: int) -> T | None:
        return self.session.get(self.model, entity_id)

    def find(
        self,
        filters: dict[str, Any] | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> Sequence[T]:
        """Return one page: text matches partially, other values exactly."""
        query = select(self.model).order_by(self.model.id)
        for field_name, value in (filters or {}).items():
            column = getattr(self.model, field_name)
            if isinstance(value, str):
                query = query.where(column.icontains(value, autoescape=True))
            else:
                query = query.where(column == value)
        offset = (page - 1) * page_size
        return self.session.scalars(query.offset(offset).limit(page_size)).all()

    def delete(self, entity: T) -> None:
        self.session.delete(entity)
        self.session.flush()


class DriverRepository(SqlAlchemyRepository[Driver]):
    model = Driver


class CarRepository(SqlAlchemyRepository[Car]):
    model = Car


class TrackRepository(SqlAlchemyRepository[Track]):
    model = Track


class RaceRepository(SqlAlchemyRepository[Race]):
    model = Race


class TyreRepository(SqlAlchemyRepository[Tyre]):
    model = Tyre


class RaceResultRepository(SqlAlchemyRepository[RaceResult]):
    model = RaceResult

    def get_podium(self, race_id: int) -> Sequence[RaceResult]:
        return self.session.scalars(
            select(RaceResult)
            .where(RaceResult.race_id == race_id)
            .order_by(RaceResult.final_position)
            .limit(3)
        ).all()

    def add_tyre_usage(self, usage: TyreUsage) -> TyreUsage:
        self.session.add(usage)
        self.session.flush()
        return usage


class UnitOfWork:
    """Groups several repository calls in a single database transaction."""

    def __init__(self, session_factory=SessionLocal) -> None:
        self.session_factory = session_factory

    def __enter__(self) -> Self:
        self.session = self.session_factory()
        self.drivers = DriverRepository(self.session)
        self.cars = CarRepository(self.session)
        self.tracks = TrackRepository(self.session)
        self.races = RaceRepository(self.session)
        self.tyres = TyreRepository(self.session)
        self.race_results = RaceResultRepository(self.session)
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        # Closing a session discards everything that was not committed.
        self.session.close()
        if isinstance(exc_value, (IntegrityError, StaleDataError)):
            # The service layer must not depend on SQLAlchemy exceptions.
            raise ConflictError(
                "Duplicated value, related entity missing or in use, "
                "or entity deleted by another client"
            ) from exc_value

    def commit(self) -> None:
        self.session.commit()
