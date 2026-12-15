"""Loading of the own credentials and validation of the other side's."""

from __future__ import annotations

import datetime as dt
import os
from dataclasses import dataclass
from getpass import getpass
from pathlib import Path

from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPrivateKey
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import NameOID

from domain.errors import SecurityError

PASSWORD_VARIABLE = "BACKOFFICE_P12_PASSWORD"


@dataclass(frozen=True)
class Credentials:
    key: RSAPrivateKey  # Secret: it never leaves this program
    certificate: x509.Certificate  # Public: it is sent to the other side
    ca: x509.Certificate  # The only issuer this program trusts


def read_password() -> bytes:
    password = os.getenv(PASSWORD_VARIABLE) or getpass("PKCS#12 password: ")
    return password.encode()


def load_credentials(p12_path: str, ca_path: str) -> Credentials:
    """Read the key and certificate (.p12) and the trusted CA (.pem)."""
    try:
        p12_content = Path(p12_path).read_bytes()
        ca = x509.load_pem_x509_certificate(Path(ca_path).read_bytes())
        key, certificate, _ = pkcs12.load_key_and_certificates(
            p12_content, read_password()
        )
    except OSError as error:
        raise SecurityError(f"Cannot read the credentials: {error}") from None
    except ValueError:
        raise SecurityError("Wrong password or invalid credentials file") from None
    return Credentials(key, certificate, ca)


def common_name(certificate: x509.Certificate) -> str:
    return certificate.subject.get_attributes_for_oid(NameOID.COMMON_NAME)[0].value


def validate_certificate(
    pem: object, ca: x509.Certificate, usage: x509.ObjectIdentifier
) -> x509.Certificate:
    """Accept only certificates signed by our CA, in date and for this usage."""
    if not isinstance(pem, str):
        raise SecurityError("A certificate is required")
    try:
        certificate = x509.load_pem_x509_certificate(pem.encode())
        certificate.verify_directly_issued_by(ca)
        usages = certificate.extensions.get_extension_for_class(x509.ExtendedKeyUsage)
    except (ValueError, TypeError, InvalidSignature, x509.InvalidVersion):
        raise SecurityError(
            "The certificate was not issued by the trusted CA"
        ) from None
    except x509.ExtensionNotFound:
        raise SecurityError("The certificate does not declare its usage") from None

    now = dt.datetime.now(dt.UTC)
    if not certificate.not_valid_before_utc <= now <= certificate.not_valid_after_utc:
        raise SecurityError("The certificate is expired or not valid yet")
    if usage not in usages.value:
        raise SecurityError("The certificate is not valid for this usage")
    return certificate
