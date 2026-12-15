"""Entry point of the client: python -m client"""

from __future__ import annotations

import argparse

from client.connection import ServerConnection
from client.menu import run_menu
from domain.errors import BadRequestError


def main() -> None:
    parser = argparse.ArgumentParser(description="Formula 1 back-office client")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5000)
    arguments = parser.parse_args()

    try:
        with ServerConnection(arguments.host, arguments.port) as connection:
            run_menu(connection)
    except (OSError, BadRequestError) as error:
        print(f"Connection error: {error}")
    except (KeyboardInterrupt, EOFError):
        print("\nBye!")


if __name__ == "__main__":
    main()
