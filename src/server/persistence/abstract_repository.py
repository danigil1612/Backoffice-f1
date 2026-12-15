"""Contract that every repository must fulfil."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from typing import Any, Generic, TypeVar

T = TypeVar("T")
ID = TypeVar("ID")


class AbstractRepository(ABC, Generic[T, ID]):
    @abstractmethod
    def add(self, entity: T) -> T: ...

    @abstractmethod
    def update(self, entity: T) -> T: ...

    @abstractmethod
    def get(self, entity_id: ID) -> T | None: ...

    @abstractmethod
    def find(
        self, filters: dict[str, Any] | None = None, page: int = 1, page_size: int = 50
    ) -> Sequence[T]: ...

    @abstractmethod
    def delete(self, entity: T) -> None: ...
