"""Authentication, session establishment and encrypted messages."""

import asyncio
import datetime as dt
from types import SimpleNamespace

import pytest
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.serialization import (
    BestAvailableEncryption,
    Encoding,
    pkcs12,
)
from cryptography.x509.oid import ExtendedKeyUsageOID

from domain.errors import SecurityError
from protocol.messages import Request, Response, decode_response, encode
from security import credentials as credentials_module
from security.credentials import Credentials, load_credentials, validate_certificate
from security.handshake import accept_session, open_session
from security.secure_stream import SecureStream

CLIENT_AUTH = ExtendedKeyUsageOID.CLIENT_AUTH


class FakeStream:
    """One end of an in-memory connection that records what it sends."""

    def __init__(self, incoming: asyncio.Queue, outgoing: asyncio.Queue) -> None:
        self.incoming = incoming
        self.outgoing = outgoing
        self.sent = []

    async def read(self) -> bytes:
        return await self.incoming.get()

    async def write(self, line: bytes) -> None:
        self.sent.append(line)
        await self.outgoing.put(line)


def create_streams() -> SimpleNamespace:
    to_server, to_client = asyncio.Queue(), asyncio.Queue()
    return SimpleNamespace(
        client=FakeStream(to_client, to_server),
        server=FakeStream(to_server, to_client),
    )


async def handshake(streams, client, server):
    return await asyncio.gather(
        open_session(streams.client, client),
        accept_session(streams.server, server),
        return_exceptions=True,
    )


def to_pem(credentials) -> str:
    return credentials.certificate.public_bytes(Encoding.PEM).decode()


def test_both_sides_share_an_encrypted_channel(identities):
    async def scenario():
        streams = create_streams()
        client, (server, name) = await handshake(
            streams, identities.client, identities.server
        )
        assert name == "client1"
        for text in (b"first\n", b"second\n"):
            await client.write(text)
            assert text.strip() not in streams.client.sent[-1]
            assert await server.read() == text
        await server.write(b"answer\n")
        assert await client.read() == b"answer\n"

    asyncio.run(scenario())


def test_intruder_is_rejected(identities):
    async def scenario():
        streams = create_streams()
        results = await handshake(streams, identities.intruder, identities.server)
        assert [type(result) for result in results] == [SecurityError] * 2

    asyncio.run(scenario())


def test_requests_without_authentication_are_rejected(identities):
    async def scenario():
        streams = create_streams()
        await streams.client.write(encode(Request("driver.list")))
        with pytest.raises(SecurityError):
            await accept_session(streams.server, identities.server)
        response = decode_response(await streams.client.read())
        assert response.error["code"] == "SECURITY_ERROR"

    asyncio.run(scenario())


def test_copied_certificate_is_useless_without_its_key(identities):
    thief = Credentials(
        identities.intruder.key, identities.client.certificate, identities.client.ca
    )

    async def scenario():
        streams = create_streams()
        client_result, _ = await handshake(streams, thief, identities.server)
        assert isinstance(client_result, SecurityError)

    asyncio.run(scenario())


def test_client_certificate_cannot_impersonate_the_server(identities):
    async def scenario():
        streams = create_streams()
        client_result, _ = await handshake(
            streams, identities.client, identities.other_client
        )
        assert isinstance(client_result, SecurityError)

    asyncio.run(scenario())


def test_recorded_server_answer_cannot_be_used_again(identities):
    async def scenario():
        streams = create_streams()
        await handshake(streams, identities.client, identities.server)
        recorded_answer = streams.server.sent[0]

        streams = create_streams()
        await streams.server.write(recorded_answer)  # Fake server, without keys
        with pytest.raises(SecurityError):
            await open_session(streams.client, identities.client)

    asyncio.run(scenario())


@pytest.mark.parametrize("error", ["x", {}])
def test_malformed_server_error(identities, error):
    async def scenario():
        streams = create_streams()
        await streams.server.write(encode(Response("error", error=error)))
        with pytest.raises(SecurityError):
            await open_session(streams.client, identities.client)

    asyncio.run(scenario())


def test_altered_repeated_or_returned_messages_are_rejected():
    async def scenario():
        streams = create_streams()
        key = AESGCM.generate_key(bit_length=256)
        client = SecureStream(streams.client, key, "client", "server")
        server = SecureStream(streams.server, key, "server", "client")

        await client.write(b"delete 1\n")
        original = await streams.server.read()

        position = len(original) // 2
        other = b"A" if original[position : position + 1] != b"A" else b"B"
        altered = original[:position] + other + original[position + 1 :]
        await streams.client.write(altered)
        with pytest.raises(SecurityError):
            await server.read()

        await streams.client.write(original)
        assert await server.read() == b"delete 1\n"
        await streams.client.write(original)  # Repeated
        with pytest.raises(SecurityError):
            await server.read()

        await streams.server.write(original)  # Returned to its sender
        with pytest.raises(SecurityError):
            await client.read()

    asyncio.run(scenario())


@pytest.mark.parametrize("pem", [None, "", "nonsense"])
def test_invalid_certificate(identities, pem):
    with pytest.raises(SecurityError):
        validate_certificate(pem, identities.ca.certificate, CLIENT_AUTH)


def test_expired_certificate(identities, monkeypatch):
    class FutureClock(dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return super().now(tz) + dt.timedelta(days=366)

    monkeypatch.setattr(
        credentials_module, "dt", SimpleNamespace(datetime=FutureClock, UTC=dt.UTC)
    )
    with pytest.raises(SecurityError, match="expired"):
        validate_certificate(
            to_pem(identities.client), identities.ca.certificate, CLIENT_AUTH
        )


def test_load_credentials(identities, tmp_path, monkeypatch):
    client = identities.client
    (tmp_path / "ca.pem").write_bytes(client.ca.public_bytes(Encoding.PEM))
    (tmp_path / "client.p12").write_bytes(
        pkcs12.serialize_key_and_certificates(
            b"client",
            client.key,
            client.certificate,
            None,
            BestAvailableEncryption(b"a"),
        )
    )
    paths = str(tmp_path / "client.p12"), str(tmp_path / "ca.pem")

    monkeypatch.setenv(credentials_module.PASSWORD_VARIABLE, "a")
    assert load_credentials(*paths).certificate == client.certificate

    monkeypatch.setenv(credentials_module.PASSWORD_VARIABLE, "wrong")
    with pytest.raises(SecurityError, match="password"):
        load_credentials(*paths)
