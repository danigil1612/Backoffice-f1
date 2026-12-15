"""Business operations. They know the Unit of Work but not the network."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import fields
from typing import Any

from domain.entities import Entity, RaceResult, TyreUsage
from domain.errors import NotFoundError, ValidationError
from domain.validation import parse_entity, parse_fields, parse_integer
from server.persistence import models
from server.persistence.repositories import UnitOfWork

MAX_PAGE_SIZE = 50

Payload = dict[str, Any]
UnitOfWorkFactory = Callable[[], UnitOfWork]


def to_entity(entity_type: type, model: Any) -> Any:
    """Copy a SQLAlchemy model into its domain entity."""
    return entity_type(**{f.name: getattr(model, f.name) for f in fields(entity_type)})


class CrudService:
    """Create, get, find, update and delete for one type of entity."""

    def __init__(
        self,
        unit_of_work_factory: UnitOfWorkFactory,
        entity_type: type[Entity],
        repository_name: str,
    ) -> None:
        self.unit_of_work_factory = unit_of_work_factory
        self.entity_type = entity_type
        self.repository_name = repository_name
        # Each entity and its model share the same class name.
        self.model_type = getattr(models, entity_type.__name__)

    def create(self, payload: Payload) -> Entity:
        entity = parse_entity(self.entity_type, payload.get("data"))
        with self.unit_of_work_factory() as uow:
            model = self._repository(uow).add(self.model_type(**vars(entity)))
            uow.commit()
            return to_entity(self.entity_type, model)

    def get(self, payload: Payload) -> Entity:
        entity_id = parse_integer("id", payload.get("id"))
        with self.unit_of_work_factory() as uow:
            return to_entity(self.entity_type, self._get_model(uow, entity_id))

    def find(self, payload: Payload) -> list[Entity]:
        filters = parse_fields(self.entity_type, payload.get("filters", {}))
        page = parse_integer("page", payload.get("page", 1))
        page_size = parse_integer("page_size", payload.get("page_size", MAX_PAGE_SIZE))
        if page_size > MAX_PAGE_SIZE:
            raise ValidationError(f"page_size must be at most {MAX_PAGE_SIZE}")
        with self.unit_of_work_factory() as uow:
            found = self._repository(uow).find(filters, page, page_size)
            return [to_entity(self.entity_type, model) for model in found]

    def update(self, payload: Payload) -> Entity:
        entity_id = parse_integer("id", payload.get("id"))
        changes = parse_fields(self.entity_type, payload.get("data"))
        with self.unit_of_work_factory() as uow:
            model = self._get_model(uow, entity_id)
            for name, value in changes.items():
                setattr(model, name, value)
            self._repository(uow).update(model)
            uow.commit()
            return to_entity(self.entity_type, model)

    def delete(self, payload: Payload) -> None:
        entity_id = parse_integer("id", payload.get("id"))
        with self.unit_of_work_factory() as uow:
            self._repository(uow).delete(self._get_model(uow, entity_id))
            uow.commit()

    def _repository(self, uow: UnitOfWork) -> Any:
        return getattr(uow, self.repository_name)

    def _get_model(self, uow: UnitOfWork, entity_id: int) -> Any:
        model = self._repository(uow).get(entity_id)
        if model is None:
            name = self.entity_type.__name__
            raise NotFoundError(f"{name} with id {entity_id} does not exist")
        return model


class RaceResultService(CrudService):
    """Operations that only exist for race results."""

    def __init__(self, unit_of_work_factory: UnitOfWorkFactory) -> None:
        super().__init__(unit_of_work_factory, RaceResult, "race_results")

    def get_podium(self, payload: Payload) -> list[RaceResult]:
        race_id = parse_integer("race_id", payload.get("race_id"))
        with self.unit_of_work_factory() as uow:
            podium = uow.race_results.get_podium(race_id)
            return [to_entity(RaceResult, model) for model in podium]

    def add_tyre_usage(self, payload: Payload) -> TyreUsage:
        usage = parse_entity(TyreUsage, payload.get("data"))
        with self.unit_of_work_factory() as uow:
            model = uow.race_results.add_tyre_usage(models.TyreUsage(**vars(usage)))
            uow.commit()
            return to_entity(TyreUsage, model)

    def list_tyre_usages(self, payload: Payload) -> list[TyreUsage]:
        result_id = parse_integer("id", payload.get("id"))
        with self.unit_of_work_factory() as uow:
            usages = self._get_model(uow, result_id).tyre_usages
            return [to_entity(TyreUsage, model) for model in usages]
