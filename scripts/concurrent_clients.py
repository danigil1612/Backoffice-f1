"""Demonstration: many clients at once while another one stays idle."""

import asyncio
import sys
import time

from client.connection import ServerConnection
from security.credentials import Credentials, load_credentials

HOST, PORT = "127.0.0.1", 5000


async def run_client(number: int, credentials: Credentials) -> None:
    async with ServerConnection(HOST, PORT, credentials) as connection:
        drivers = await connection.send("driver.list", {})
        print(f"Client {number}: {len(drivers)} drivers received")


async def main() -> None:
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    credentials = load_credentials("certs/client2.p12", "certs/ca.crt.pem")
    async with ServerConnection(HOST, PORT, credentials):
        print("An idle client is connected and sends nothing")
        start = time.perf_counter()
        await asyncio.gather(
            *(run_client(number, credentials) for number in range(count))
        )
        print(f"{count} clients served in {time.perf_counter() - start:.2f} s")


if __name__ == "__main__":
    asyncio.run(main())
