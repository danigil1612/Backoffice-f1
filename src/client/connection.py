"""Client side of the protocol over an asynchronous TCP connection."""

from __future__ import annotations

import asyncio
import itertools
from typing import Any, Self

from protocol.messages import Request, decode_response, encode
from protocol.stream import READER_LIMIT, MessageStream
from security.credentials import Credentials
from security.handshake import open_session


class ServerError(Exception):
    """The server answered with an error."""


class ServerConnection:
    def __init__(self, host: str, port: int, credentials: Credentials) -> None:
        self.host = host
        self.port = port
        self.credentials = credentials
        self._request_ids = itertools.count(1)

    async def __aenter__(self) -> Self:
        reader, writer = await asyncio.open_connection(
            self.host, self.port, limit=READER_LIMIT
        )
        stream = MessageStream(reader, writer)
        try:
            self._stream = await open_session(stream, self.credentials)
        except BaseException:
            await stream.close()  # __aexit__ is not called if __aenter__ fails
            raise
        return self

    async def __aexit__(self, exc_type, exc_value, traceback) -> None:
        await self._stream.close()

    async def send(self, operation: str, payload: dict[str, Any]) -> Any:
        """Send one request, wait for its response and return the data."""
        request = Request(operation, payload, next(self._request_ids))
        await self._stream.write(encode(request))
        line = await self._stream.read()
        if line is None:
            raise ConnectionError("The server closed the connection")
        response = decode_response(line)
        if response.error is not None:
            error = response.error
            raise ServerError(f"{error['code']}: {error['message']}")
        if response.request_id != request.request_id:
            raise ConnectionError("The response does not match the request")
        return response.data
