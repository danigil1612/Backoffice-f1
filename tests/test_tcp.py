"""End-to-end tests with a real socket on a free local port."""

import socket
import subprocess
import sys
import threading

import pytest

from client.connection import ServerConnection, ServerError
from protocol.messages import MAX_MESSAGE_BYTES, decode_response
from server.router import create_router
from server.tcp_server import TcpServer


@pytest.fixture
def address(unit_of_work_factory):
    server = TcpServer("127.0.0.1", 0, create_router(unit_of_work_factory))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server.address


def test_client_and_server(address):
    with ServerConnection(*address) as connection:
        tyre = connection.send("tyre.create", {"data": {"compound_name": "Soft"}})
        assert connection.send("tyre.get", {"id": tyre["id"]}) == tyre
        with pytest.raises(ServerError, match="CONFLICT"):
            connection.send("tyre.create", {"data": {"compound_name": "Soft"}})
        assert connection.send("tyre.list", {}) == [tyre]


@pytest.mark.parametrize("content", [b"nonsense\n", b"x" * (MAX_MESSAGE_BYTES + 1)])
def test_server_survives_bad_clients(address, content):
    with socket.create_connection(address) as bad_client:
        bad_client.sendall(content)
        assert decode_response(bad_client.recv(4096)).status == "error"
    with ServerConnection(*address) as connection:
        assert connection.send("tyre.list", {}) == []


def test_client_does_not_load_sqlalchemy():
    code = "import sys, client.__main__; sys.exit('sqlalchemy' in sys.modules)"
    assert subprocess.run([sys.executable, "-c", code], check=False).returncode == 0
