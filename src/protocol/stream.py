"""Message framing: TCP is a byte stream, so each message ends with a newline."""

from __future__ import annotations

from typing import BinaryIO

from domain.errors import BadRequestError
from protocol.messages import DELIMITER, MAX_MESSAGE_BYTES


def read_line(stream: BinaryIO) -> bytes | None:
    """Read one complete message, or None if the other side disconnected."""
    line = stream.readline(MAX_MESSAGE_BYTES + 1)
    if len(line) > MAX_MESSAGE_BYTES:
        raise BadRequestError(f"The message exceeds {MAX_MESSAGE_BYTES} bytes")
    if not line.endswith(DELIMITER):
        return None
    return line
