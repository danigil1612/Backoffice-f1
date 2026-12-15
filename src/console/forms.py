"""Description of the fields the user can fill in for each entity."""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from domain.models import Car, Driver, Race, RaceResult, Track, Tyre, TyreUsage


@dataclass(frozen=True)
class EntityForm:
    """Links a menu entry with its model, repository and editable fields."""

    label: str
    model: type
    repository_name: str
    fields: dict[str, Callable[[str], Any]]


FORMS = [
    EntityForm(
        "Drivers",
        Driver,
        "drivers",
        {"name": str, "nationality": str, "number": int},
    ),
    EntityForm(
        "Cars",
        Car,
        "cars",
        {
            "chassis_code": str,
            "engine_supplier": str,
            "horsepower": int,
            "weight_kg": float,
            "driver_id": int,
        },
    ),
    EntityForm(
        "Tracks",
        Track,
        "tracks",
        {"name": str, "country": str, "length_km": float},
    ),
    EntityForm(
        "Races",
        Race,
        "races",
        {
            "grand_prix_name": str,
            "date": dt.date.fromisoformat,
            "season": int,
            "track_id": int,
        },
    ),
    EntityForm(
        "Tyres",
        Tyre,
        "tyres",
        {"compound_name": str, "description": str},
    ),
    EntityForm(
        "Race results",
        RaceResult,
        "race_results",
        {
            "final_position": int,
            "points": float,
            "total_time": str,
            "driver_id": int,
            "race_id": int,
        },
    ),
]

TYRE_USAGE_FORM = EntityForm(
    "Tyre usages",
    TyreUsage,
    "race_results",
    {
        "result_id": int,
        "stint": int,
        "tyre_id": int,
        "laps": int,
        "usage_number": int,
    },
)
