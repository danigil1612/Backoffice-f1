"""Domain entities.

They are plain dataclasses: the server converts SQLAlchemy models into them
before sending data, and the client uses their fields to build its forms.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from typing import Any


def text(max_length: int) -> Any:
    """Declare a required text field with a maximum length."""
    return field(metadata={"max_length": max_length})


@dataclass(kw_only=True)
class Entity:
    id: int | None = None


@dataclass(kw_only=True)
class Driver(Entity):
    name: str = text(100)
    nationality: str = text(60)
    number: int


@dataclass(kw_only=True)
class Car(Entity):
    chassis_code: str = text(50)
    engine_supplier: str = text(80)
    horsepower: int
    weight_kg: float
    driver_id: int


@dataclass(kw_only=True)
class Track(Entity):
    name: str = text(100)
    country: str = text(80)
    length_km: float


@dataclass(kw_only=True)
class Race(Entity):
    grand_prix_name: str = text(120)
    date: dt.date
    season: int
    track_id: int


@dataclass(kw_only=True)
class Tyre(Entity):
    compound_name: str = text(50)
    description: str | None = field(default=None, metadata={"max_length": 500})


@dataclass(kw_only=True)
class RaceResult(Entity):
    final_position: int
    points: float = field(metadata={"allow_zero": True})
    total_time: str | None = field(default=None, metadata={"max_length": 40})
    driver_id: int
    race_id: int


@dataclass(kw_only=True)
class TyreUsage:
    """Tyre used in one stint; identified by the pair (result_id, stint)."""

    result_id: int
    stint: int
    tyre_id: int
    laps: int
    usage_number: int


# Names used in the protocol operations ("driver.create", "race.list"...).
ENTITIES: dict[str, type[Entity]] = {
    "driver": Driver,
    "car": Car,
    "track": Track,
    "race": Race,
    "tyre": Tyre,
    "race_result": RaceResult,
}
