"""Blocking TCP server: it attends one client at a time."""

from __future__ import annotations

import logging
import os
import socket

from domain.errors import BadRequestError
from protocol.messages import Response, encode
from protocol.stream import read_line
from server.router import Router

logger = logging.getLogger(__name__)


class TcpServer:
    def __init__(self, host: str, port: int, router: Router) -> None:
        self.router = router
        self.listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        if os.name == "posix":
            # Allows restarting at once. On Windows this option would let two
            # servers share the port, so it is not used there.
            self.listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.listener.bind((host, port))
        self.listener.listen()
        self.address = self.listener.getsockname()

    def serve_forever(self) -> None:
        logger.info("Listening on %s:%s", *self.address)
        while True:
            connection, address = self.listener.accept()  # Blocks
            logger.info("Client connected: %s:%s", *address)
            with connection:
                try:
                    self.handle_client(connection)
                except OSError as error:
                    logger.warning("Connection lost: %s", error)
            logger.info("Client disconnected: %s:%s", *address)

    def handle_client(self, connection: socket.socket) -> None:
        """Answer requests until the client closes the connection."""
        with connection.makefile("rb") as stream:
            while True:
                try:
                    line = read_line(stream)  # Blocks
                except BadRequestError as error:
                    # The next message cannot be located, so we disconnect.
                    connection.sendall(encode(Response.failure(error)))
                    return
                if line is None:
                    return
                connection.sendall(self.router.handle_line(line))
