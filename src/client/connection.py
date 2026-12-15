"""Client side of the protocol over a blocking TCP socket."""

from __future__ import annotations

import itertools
import socket
from typing import Any, Self

from protocol.messages import Request, decode_response, encode
from protocol.stream import read_line


class ServerError(Exception):
    """The server answered with an error."""


class ServerConnection:
    def __init__(self, host: str, port: int) -> None:
        self._socket = socket.create_connection((host, port))
        self._stream = self._socket.makefile("rb")
        self._request_ids = itertools.count(1)

    def __enter__(self) -> Self:
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self._stream.close()
        self._socket.close()

    def send(self, operation: str, payload: dict[str, Any]) -> Any:
        """Send one request, wait for its response and return the data."""
        request = Request(operation, payload, next(self._request_ids))
        self._socket.sendall(encode(request))
        line = read_line(self._stream)  # Blocks
        if line is None:
            raise ConnectionError("The server closed the connection")
        response = decode_response(line)
        if response.error is not None:
            error = response.error
            raise ServerError(f"{error['code']}: {error['message']}")
        if response.request_id != request.request_id:
            raise ConnectionError("The response does not match the request")
        return response.data
