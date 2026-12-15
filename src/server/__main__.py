"""Entry point of the server: python -m server"""

from __future__ import annotations

import argparse
import asyncio
import logging

from domain.errors import SecurityError
from security.credentials import load_credentials
from server.persistence.repositories import UnitOfWork
from server.router import create_router
from server.tcp_server import TcpServer


def main() -> None:
    parser = argparse.ArgumentParser(description="Formula 1 back-office server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument("--credentials", default="certs/server.p12")
    parser.add_argument("--ca", default="certs/ca.crt.pem")
    arguments = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    try:
        credentials = load_credentials(arguments.credentials, arguments.ca)
    except SecurityError as error:
        parser.exit(1, f"{error}\n")
    router = create_router(UnitOfWork)
    server = TcpServer(arguments.host, arguments.port, router, credentials)
    try:
        # The default Windows loop closes the port if a client resets the
        # connection while it is being accepted. The selector loop does not.
        asyncio.run(server.serve_forever(), loop_factory=asyncio.SelectorEventLoop)
    except KeyboardInterrupt:
        print("Bye!")


if __name__ == "__main__":
    main()
