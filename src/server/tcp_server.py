"""Asynchronous TCP server: one task per client on a single event loop."""

from __future__ import annotations

import asyncio
import logging
from concurrent.futures import ThreadPoolExecutor

from domain.errors import BackOfficeError, BadRequestError
from protocol.messages import Response, encode
from protocol.stream import READER_LIMIT, MessageStream
from security.credentials import Credentials
from security.handshake import accept_session
from security.secure_stream import SecureStream
from server.router import Router

logger = logging.getLogger(__name__)

HANDSHAKE_TIMEOUT_SECONDS = 10
IDLE_TIMEOUT_SECONDS = 600
DATABASE_THREADS = 5  # Same size as the SQLAlchemy connection pool


class TcpServer:
    def __init__(
        self, host: str, port: int, router: Router, credentials: Credentials
    ) -> None:
        self.host = host
        self.port = port
        self.router = router
        self.credentials = credentials
        self._client_tasks: set[asyncio.Task] = set()
        self._database_threads = ThreadPoolExecutor(DATABASE_THREADS)

    async def start(self) -> None:
        """Open the port. asyncio creates one task for each new client."""
        self._server = await asyncio.start_server(
            self.handle_client, self.host, self.port, limit=READER_LIMIT
        )
        self.address = self._server.sockets[0].getsockname()
        logger.info("Listening on %s:%s", *self.address[:2])

    async def stop(self) -> None:
        """Stop accepting clients and close the connections that are open."""
        self._server.close()
        for task in self._client_tasks:
            task.cancel()
        await asyncio.gather(*self._client_tasks, return_exceptions=True)
        self._database_threads.shutdown()
        logger.info("Server stopped")

    async def serve_forever(self) -> None:
        await self.start()
        try:
            while True:
                # Waking up every second lets Windows notice Ctrl+C.
                await asyncio.sleep(1)
        finally:
            await self.stop()

    async def handle_client(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        """Own one connection from the beginning to the end."""
        address = "{}:{}".format(*writer.get_extra_info("peername"))
        task = asyncio.current_task()
        self._client_tasks.add(task)
        stream = MessageStream(reader, writer)
        logger.info("Client connected: %s (%s)", address, len(self._client_tasks))
        try:
            async with asyncio.timeout(HANDSHAKE_TIMEOUT_SECONDS):
                secure_stream, name = await accept_session(stream, self.credentials)
            logger.info("Certificate accepted: %s is %s", address, name)
            await self.answer_requests(secure_stream)
        except BackOfficeError as error:
            logger.warning("Client rejected: %s (%s)", address, error)
        except TimeoutError:
            logger.info("Client timed out: %s", address)
        except OSError as error:
            logger.warning("Connection lost: %s (%s)", address, error)
        finally:
            self._client_tasks.discard(task)
            await stream.close()
            logger.info("Client disconnected: %s", address)

    async def answer_requests(self, stream: SecureStream) -> None:
        """Answer requests until the client closes the connection."""
        loop = asyncio.get_running_loop()
        while True:
            async with asyncio.timeout(IDLE_TIMEOUT_SECONDS):
                try:
                    line = await stream.read()
                except BadRequestError as error:
                    # The next message cannot be located, so we disconnect.
                    await stream.write(encode(Response.failure(error)))
                    return
            if line is None:
                return
            # SQLAlchemy blocks, so it runs in a thread, not in the event loop.
            response = await loop.run_in_executor(
                self._database_threads, self.router.handle_line, line
            )
            async with asyncio.timeout(IDLE_TIMEOUT_SECONDS):
                await stream.write(response)
