import datetime as dt
import io

import pytest

from domain.errors import BadRequestError, NotFoundError
from protocol.messages import (
    MAX_MESSAGE_BYTES,
    Request,
    Response,
    decode_request,
    decode_response,
    encode,
)
from protocol.stream import read_line


def test_request_round_trip():
    request = Request("driver.create", {"data": {"name": "Pérez\nJr"}}, 7)
    line = encode(request)
    assert line.count(b"\n") == 1
    assert decode_request(line) == request


def test_response_round_trip():
    response = Response.success([{"date": dt.date(2026, 5, 24)}], 7)
    assert decode_response(encode(response)).data == [{"date": "2026-05-24"}]


def test_error_response():
    response = decode_response(encode(Response.failure(NotFoundError("Nope"), 7)))
    assert response.status == "error"
    assert response.error == {"code": "NOT_FOUND", "message": "Nope"}


@pytest.mark.parametrize(
    "line",
    [
        b"not json\n",
        b"\xff\n",
        b"[]\n",
        b"{}\n",
        b'{"operation": 1}\n',
        b'{"operation": "driver.get", "payload": []}\n',
        b'{"operation": "driver.get", "request_id": "1"}\n',
        b"[" * 200_000 + b"\n",
    ],
)
def test_invalid_requests(line):
    with pytest.raises(BadRequestError):
        decode_request(line)


def test_read_line_separates_messages():
    stream = io.BytesIO(b"one\ntwo\nincomplete")
    assert read_line(stream) == b"one\n"
    assert read_line(stream) == b"two\n"
    assert read_line(stream) is None


def test_read_line_rejects_long_messages():
    with pytest.raises(BadRequestError):
        read_line(io.BytesIO(b"x" * (MAX_MESSAGE_BYTES + 1) + b"\n"))
