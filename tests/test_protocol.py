import asyncio
import datetime as dt
from unittest.mock import Mock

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
from protocol.stream import READER_LIMIT, MessageStream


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


def read_messages(content: bytes, count: int) -> list[bytes | None]:
    async def read():
        reader = asyncio.StreamReader(limit=READER_LIMIT)
        reader.feed_data(content)
        reader.feed_eof()
        stream = MessageStream(reader, Mock())
        return [await stream.read() for _ in range(count)]

    return asyncio.run(read())


def test_stream_separates_messages():
    messages = read_messages(b"one\ntwo\nincomplete", 3)
    assert messages == [b"one\n", b"two\n", None]


def test_stream_limits_the_message_size():
    longest = b"x" * (MAX_MESSAGE_BYTES - 1) + b"\n"
    assert read_messages(longest, 1) == [longest]
    with pytest.raises(BadRequestError):
        read_messages(b"x" + longest, 1)
