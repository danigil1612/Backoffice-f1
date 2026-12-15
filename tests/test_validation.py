import datetime as dt

import pytest

from domain.entities import Driver, Race, RaceResult, Tyre
from domain.errors import ValidationError
from domain.validation import parse_entity, parse_fields

DRIVER = {"name": "Fernando Alonso", "nationality": "Spain", "number": 14}


def test_valid_entity():
    assert parse_entity(Driver, DRIVER) == Driver(**DRIVER)


def test_date_is_converted():
    assert parse_fields(Race, {"date": "2026-05-24"}) == {"date": dt.date(2026, 5, 24)}


def test_optional_field_can_be_missing():
    assert parse_entity(Tyre, {"compound_name": "Soft"}).description is None


def test_points_can_be_zero():
    assert parse_fields(RaceResult, {"points": 0}) == {"points": 0.0}


@pytest.mark.parametrize(
    "change",
    [
        {"name": ""},
        {"name": None},
        {"name": "x" * 101},
        {"name": "\ud800"},
        {"number": "14"},
        {"number": True},
        {"number": 0},
        {"number": 2**31},
        {"id": 5},
        {"unknown": 1},
    ],
)
def test_invalid_driver_fields(change):
    with pytest.raises(ValidationError):
        parse_entity(Driver, DRIVER | change)


def test_missing_field():
    with pytest.raises(ValidationError, match="number"):
        parse_entity(Driver, {"name": "A", "nationality": "B"})


@pytest.mark.parametrize("value", ["24/05/2026", 20260524, None])
def test_invalid_date(value):
    with pytest.raises(ValidationError):
        parse_fields(Race, {"date": value})


@pytest.mark.parametrize("value", [-1, float("nan"), float("inf"), "1"])
def test_invalid_points(value):
    with pytest.raises(ValidationError):
        parse_fields(RaceResult, {"points": value})
