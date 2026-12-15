"""Message framing over asyncio streams: each message ends with a newline."""

from __future__ import annotations

import asyncio

from domain.errors import BadRequestError
from protocol.messages import DELIMITER, MAX_MESSAGE_BYTES

# StreamReader counts the bytes before the delimiter.
READER_LIMIT = MAX_MESSAGE_BYTES - len(DELIMITER)
CLOSE_TIMEOUT_SECONDS = 2


class MessageStream:
    """Reads and writes complete messages on one TCP connection."""

    def __init__(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        self._reader = reader
        self._writer = writer

    async def read(self) -> bytes | None:
        """Return one message, or None if the other side disconnected."""
        try:
            return await self._reader.readuntil(DELIMITER)
        except asyncio.IncompleteReadError:
            return None
        except asyncio.LimitOverrunError:
            raise BadRequestError(
                f"The message exceeds {MAX_MESSAGE_BYTES} bytes"
            ) from None

    async def write(self, line: bytes) -> None:
        self._writer.write(line)
        await self._writer.drain()  # Waits if the other side reads slowly

    async def close(self) -> None:
        self._writer.close()
        try:
            async with asyncio.timeout(CLOSE_TIMEOUT_SECONDS):
                await self._writer.wait_closed()
        except OSError:  # Connection already broken, or timeout
            self._writer.transport.abort()
