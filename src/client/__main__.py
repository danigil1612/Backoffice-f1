"""Entry point of the client: python -m client"""

from __future__ import annotations

import argparse
import asyncio

from client.connection import ServerConnection
from client.menu import run_menu
from domain.errors import BackOfficeError
from security.credentials import Credentials, load_credentials


async def run_client(host: str, port: int, credentials: Credentials) -> None:
    async with ServerConnection(host, port, credentials) as connection:
        await run_menu(connection)


def main() -> None:
    parser = argparse.ArgumentParser(description="Formula 1 back-office client")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument("--credentials", default="certs/client1.p12")
    parser.add_argument("--ca", default="certs/ca.crt.pem")
    arguments = parser.parse_args()

    try:
        credentials = load_credentials(arguments.credentials, arguments.ca)
        asyncio.run(run_client(arguments.host, arguments.port, credentials))
    except (OSError, BackOfficeError) as error:
        print(f"Connection error: {error}")
    except (KeyboardInterrupt, EOFError):
        print("\nBye!")


if __name__ == "__main__":
    main()
