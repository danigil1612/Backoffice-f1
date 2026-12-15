"""Encrypted messages: same interface as MessageStream, but using AES-GCM."""

from __future__ import annotations

import base64
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from domain.errors import SecurityError
from protocol.messages import DELIMITER
from protocol.stream import MessageStream

NONCE_BYTES = 12


class SecureStream:
    def __init__(
        self, stream: MessageStream, session_key: bytes, own_name: str, peer_name: str
    ) -> None:
        self._stream = stream
        self._cipher = AESGCM(session_key)
        self._own_name = own_name
        self._peer_name = peer_name
        self._sent = 0
        self._received = 0

    async def write(self, line: bytes) -> None:
        nonce = os.urandom(NONCE_BYTES)  # Must be different in every message
        header = f"{self._own_name}:{self._sent}".encode()
        encrypted = self._cipher.encrypt(nonce, line, header)
        self._sent += 1
        # Base64 never contains a line break, so the framing is still valid.
        await self._stream.write(base64.b64encode(nonce + encrypted) + DELIMITER)

    async def read(self) -> bytes | None:
        line = await self._stream.read()
        if line is None:
            return None
        # The header is not sent. Both sides calculate it, so a message that is
        # repeated, reordered or returned to its sender cannot be decrypted.
        header = f"{self._peer_name}:{self._received}".encode()
        try:
            content = base64.b64decode(line)
            nonce, encrypted = content[:NONCE_BYTES], content[NONCE_BYTES:]
            decrypted = self._cipher.decrypt(nonce, encrypted, header)
        except (ValueError, InvalidTag):
            raise SecurityError(
                "Message altered or encrypted with another key"
            ) from None
        self._received += 1
        return decrypted

    async def close(self) -> None:
        await self._stream.close()
