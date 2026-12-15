"""Session establishment: certificates first, then a shared AES key."""

from __future__ import annotations

import base64
import os

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.serialization import Encoding
from cryptography.x509.oid import ExtendedKeyUsageOID

from domain.errors import BackOfficeError, SecurityError
from protocol.messages import (
    Request,
    Response,
    decode_request,
    decode_response,
    encode,
)
from protocol.stream import MessageStream
from security.credentials import Credentials, common_name, validate_certificate
from security.secure_stream import SecureStream

OPEN_SESSION = "session.open"
CHALLENGE_BYTES = 32
SERVER, CLIENT = "server", "client"

ENCRYPTION_PADDING = padding.OAEP(
    mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None
)
SIGNATURE_PADDING = padding.PSS(
    mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.DIGEST_LENGTH
)


def _to_pem(credentials: Credentials) -> str:
    return credentials.certificate.public_bytes(Encoding.PEM).decode()


async def accept_session(
    stream: MessageStream, credentials: Credentials
) -> tuple[SecureStream, str]:
    """Server side. Return the encrypted stream and the name of the client."""
    line = await stream.read()
    if line is None:
        raise SecurityError("The client disconnected before authenticating")
    try:
        request = decode_request(line)
        if request.operation != OPEN_SESSION:
            raise SecurityError("Authentication is required")
        client_certificate = validate_certificate(
            request.payload.get("certificate"),
            credentials.ca,
            ExtendedKeyUsageOID.CLIENT_AUTH,
        )
    except BackOfficeError as error:
        await stream.write(encode(Response.failure(error)))
        raise

    session_key = AESGCM.generate_key(bit_length=256)
    # Only the owner of the client's private key can decrypt the session key.
    encrypted_key = client_certificate.public_key().encrypt(
        session_key, ENCRYPTION_PADDING
    )
    # The signature proves that the real server created this session key. It
    # includes the client's message, which has a random challenge, so an old
    # answer cannot be used again.
    signature = credentials.key.sign(
        line + encrypted_key, SIGNATURE_PADDING, hashes.SHA256()
    )
    data = {
        "certificate": _to_pem(credentials),
        "encrypted_key": base64.b64encode(encrypted_key).decode(),
        "signature": base64.b64encode(signature).decode(),
    }
    await stream.write(encode(Response.success(data, request.request_id)))
    secure_stream = SecureStream(stream, session_key, SERVER, CLIENT)
    return secure_stream, common_name(client_certificate)


async def open_session(stream: MessageStream, credentials: Credentials) -> SecureStream:
    """Client side. Return the encrypted stream."""
    challenge = os.urandom(CHALLENGE_BYTES).hex()
    payload = {"certificate": _to_pem(credentials), "challenge": challenge}
    sent_line = encode(Request(OPEN_SESSION, payload))
    await stream.write(sent_line)
    line = await stream.read()
    if line is None:
        raise SecurityError("The server closed the connection")
    response = decode_response(line)
    if response.error is not None:
        raise SecurityError(f"Rejected by the server: {response.error}")

    try:
        server_certificate = validate_certificate(
            response.data["certificate"],
            credentials.ca,
            ExtendedKeyUsageOID.SERVER_AUTH,
        )
        encrypted_key = base64.b64decode(response.data["encrypted_key"])
        signature = base64.b64decode(response.data["signature"])
        server_certificate.public_key().verify(
            signature, sent_line + encrypted_key, SIGNATURE_PADDING, hashes.SHA256()
        )
        session_key = credentials.key.decrypt(encrypted_key, ENCRYPTION_PADDING)
    except (KeyError, TypeError, ValueError, InvalidSignature):
        raise SecurityError("The server sent an invalid session key") from None
    return SecureStream(stream, session_key, CLIENT, SERVER)
