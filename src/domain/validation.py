"""Validation and conversion between JSON values and entity fields."""

from __future__ import annotations

import datetime as dt
from dataclasses import MISSING, Field, fields
from typing import Any, TypeVar, get_args, get_type_hints

from domain.errors import ValidationError

MAX_NUMBER = 2**31 - 1  # Largest value of an INTEGER column in PostgreSQL

T = TypeVar("T")


def editable_fields(entity_type: type) -> dict[str, Field]:
    """Return every field except the id, which the database generates."""
    return {f.name: f for f in fields(entity_type) if f.name != "id"}


def is_required(field: Field) -> bool:
    return field.default is MISSING


def field_type(entity_type: type, name: str) -> type:
    """Return the Python type of a field ("str | None" gives str)."""
    hint = get_type_hints(entity_type)[name]
    return next((arg for arg in get_args(hint) if arg is not type(None)), hint)


def parse_integer(name: str, value: Any) -> int:
    # bool is a subclass of int, so it has to be rejected explicitly.
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValidationError(f"{name} must be an integer")
    if not 1 <= value <= MAX_NUMBER:
        raise ValidationError(f"{name} must be between 1 and {MAX_NUMBER}")
    return value


def parse_decimal(name: str, value: Any, allow_zero: bool) -> float:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise ValidationError(f"{name} must be a number")
    # Every comparison with NaN is false, so NaN is rejected here too.
    if not 0 <= value <= MAX_NUMBER:
        raise ValidationError(f"{name} must be between 0 and {MAX_NUMBER}")
    if value == 0 and not allow_zero:
        raise ValidationError(f"{name} must be greater than 0")
    return float(value)


def parse_text(name: str, value: Any, max_length: int) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{name} must be a non-empty text")
    if len(value) > max_length:
        raise ValidationError(f"{name} must have at most {max_length} characters")
    if not value.isprintable():
        raise ValidationError(f"{name} contains invalid characters")
    return value.strip()


def parse_date(name: str, value: Any) -> dt.date:
    try:
        return dt.date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValidationError(f"{name} must be a date: YYYY-MM-DD") from None


def parse_value(entity_type: type, field: Field, value: Any) -> Any:
    """Convert one JSON value to the type declared in the entity."""
    if value is None and not is_required(field):
        return None
    expected_type = field_type(entity_type, field.name)
    if expected_type is int:
        return parse_integer(field.name, value)
    if expected_type is float:
        allow_zero = field.metadata.get("allow_zero", False)
        return parse_decimal(field.name, value, allow_zero)
    if expected_type is dt.date:
        return parse_date(field.name, value)
    return parse_text(field.name, value, field.metadata["max_length"])


def parse_fields(entity_type: type, data: Any) -> dict[str, Any]:
    """Validate the received fields, which can be only some of them."""
    if not isinstance(data, dict):
        raise ValidationError("The entity fields must be sent as an object")
    known_fields = editable_fields(entity_type)
    unknown = sorted(set(data) - set(known_fields))
    if unknown:
        raise ValidationError(f"Unknown fields: {', '.join(unknown)}")
    return {
        name: parse_value(entity_type, known_fields[name], value)
        for name, value in data.items()
    }


def parse_entity(entity_type: type[T], data: Any) -> T:
    """Validate a complete entity."""
    values = parse_fields(entity_type, data)
    missing = [
        name
        for name, field in editable_fields(entity_type).items()
        if is_required(field) and name not in values
    ]
    if missing:
        raise ValidationError(f"Missing fields: {', '.join(missing)}")
    return entity_type(**values)
