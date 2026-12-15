"""End-to-end tests with real connections on a free local port."""

import asyncio
import subprocess
import sys
import time
from contextlib import asynccontextmanager

import pytest

from client.connection import ServerConnection, ServerError
from protocol.messages import MAX_MESSAGE_BYTES, decode_response
from protocol.stream import MessageStream
from security.handshake import open_session
from server import tcp_server
from server.router import Router, create_router
from server.tcp_server import TcpServer


@asynccontextmanager
async def running_server(router, identities):
    server = TcpServer("127.0.0.1", 0, router, identities.server)
    await server.start()
    try:
        yield server
    finally:
        await server.stop()


@pytest.fixture
def router(unit_of_work_factory):
    return create_router(unit_of_work_factory)


def test_client_and_server(router, identities):
    async def scenario():
        async with (
            running_server(router, identities) as server,
            ServerConnection(*server.address, identities.client) as connection,
        ):
            payload = {"data": {"compound_name": "Soft"}}
            tyre = await connection.send("tyre.create", payload)
            assert await connection.send("tyre.get", {"id": tyre["id"]}) == tyre
            with pytest.raises(ServerError, match="CONFLICT"):
                await connection.send("tyre.create", payload)

    asyncio.run(scenario())


def test_concurrent_writes(router, identities):
    async def create_tyre(address, number):
        async with ServerConnection(*address, identities.client) as connection:
            data = {"compound_name": f"Tyre {number}"}
            return await connection.send("tyre.create", {"data": data})

    async def scenario():
        async with running_server(router, identities) as server:
            tyres = await asyncio.gather(
                *(create_tyre(server.address, number) for number in range(20))
            )
        assert len({tyre["id"] for tyre in tyres}) == 20

    asyncio.run(scenario())


def test_slow_operations_run_at_the_same_time(identities):
    async def scenario():
        router = Router()
        router.register("slow", lambda payload: time.sleep(0.5))

        async def request(address):
            async with ServerConnection(*address, identities.client) as connection:
                await connection.send("slow", {})

        async with running_server(router, identities) as server:
            start = time.perf_counter()
            await asyncio.gather(*(request(server.address) for _ in range(4)))
            # One after another they would need 2 seconds.
            assert time.perf_counter() - start < 1.5

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "content", [b"", b"incomplete", b"x" * (MAX_MESSAGE_BYTES + 1)]
)
def test_failing_clients_do_not_affect_others(router, content, identities):
    async def scenario():
        async with running_server(router, identities) as server:
            async with ServerConnection(
                *server.address, identities.client
            ) as connection:
                _, writer = await asyncio.open_connection(*server.address)
                writer.write(content)
                writer.transport.abort()  # Disconnect without saying goodbye
                assert await connection.send("tyre.list", {}) == []

    asyncio.run(scenario())


def test_invalid_message_keeps_the_connection_open(router, identities):
    async def scenario():
        async with running_server(router, identities) as server:
            reader, writer = await asyncio.open_connection(*server.address)
            stream = await open_session(
                MessageStream(reader, writer), identities.client
            )
            for _ in range(2):
                await stream.write(b"nonsense\n")
                response = decode_response(await stream.read())
                assert response.error["code"] == "BAD_REQUEST"
            await stream.close()

    asyncio.run(scenario())


@pytest.mark.parametrize("authenticated", [False, True])
def test_idle_client_is_disconnected(router, identities, monkeypatch, authenticated):
    name = "IDLE_TIMEOUT_SECONDS" if authenticated else "HANDSHAKE_TIMEOUT_SECONDS"
    monkeypatch.setattr(tcp_server, name, 0.1)

    async def scenario():
        async with running_server(router, identities) as server:
            reader, writer = await asyncio.open_connection(*server.address)
            stream = MessageStream(reader, writer)
            if authenticated:
                await open_session(stream, identities.client)
            assert await asyncio.wait_for(reader.read(), timeout=5) == b""
            await stream.close()

    asyncio.run(scenario())


def test_stop_closes_open_connections(router, identities):
    async def scenario():
        async with running_server(router, identities) as server:
            connection = ServerConnection(*server.address, identities.client)
            await connection.__aenter__()
            await connection.send("tyre.list", {})
        with pytest.raises(ConnectionError):
            await connection.send("tyre.list", {})
        await connection.__aexit__(None, None, None)

    asyncio.run(asyncio.wait_for(scenario(), timeout=10))


def test_client_does_not_load_sqlalchemy():
    code = "import sys, client.__main__; sys.exit('sqlalchemy' in sys.modules)"
    assert subprocess.run([sys.executable, "-c", code], check=False).returncode == 0
