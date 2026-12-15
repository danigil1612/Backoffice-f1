"""Serialization of requests and responses: one JSON object per line."""

from __future__ import annotations

import datetime as dt
import json
from dataclasses import asdict, dataclass, field
from typing import Any

from domain.errors import BackOfficeError, BadRequestError

MAX_MESSAGE_BYTES = 256 * 1024
DELIMITER = b"\n"


@dataclass(frozen=True)
class Request:
    operation: str
    payload: dict[str, Any] = field(default_factory=dict)
    request_id: int | None = None


@dataclass(frozen=True)
class Response:
    status: str
    data: Any = None
    error: dict[str, str] | None = None
    request_id: int | None = None

    @classmethod
    def success(cls, data: Any, request_id: int | None) -> Response:
        return cls("ok", data=data, request_id=request_id)

    @classmethod
    def failure(cls, error: BackOfficeError, request_id: int | None = None) -> Response:
        details = {"code": error.code, "message": str(error)}
        return cls("error", error=details, request_id=request_id)


def _serialize_date(value: Any) -> str:
    if isinstance(value, dt.date):
        return value.isoformat()
    raise TypeError(f"{type(value).__name__} cannot be sent as JSON")


def encode(message: Request | Response) -> bytes:
    """Convert a message to bytes. json.dumps escapes inner line breaks."""
    return json.dumps(asdict(message), default=_serialize_date).encode() + DELIMITER


def _decode_object(line: bytes) -> dict[str, Any]:
    try:
        content = json.loads(line)
    except (ValueError, RecursionError):
        raise BadRequestError("The message is not valid JSON") from None
    if not isinstance(content, dict):
        raise BadRequestError("The message must be a JSON object")
    return content


def decode_request(line: bytes) -> Request:
    content = _decode_object(line)
    operation = content.get("operation")
    payload = content.get("payload", {})
    request_id = content.get("request_id")
    if not isinstance(operation, str):
        raise BadRequestError("operation must be a text")
    if not isinstance(payload, dict):
        raise BadRequestError("payload must be an object")
    if request_id is not None and type(request_id) is not int:
        raise BadRequestError("request_id must be an integer")
    return Request(operation, payload, request_id)


def decode_response(line: bytes) -> Response:
    content = _decode_object(line)
    if content.get("status") not in ("ok", "error"):
        raise BadRequestError("The response has an invalid status")
    return Response(
        content["status"],
        content.get("data"),
        content.get("error"),
        content.get("request_id"),
    )
