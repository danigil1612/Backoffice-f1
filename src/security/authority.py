"""Creation of the Certification Authority (CA) and the certificates it signs."""

from __future__ import annotations

import datetime as dt

from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

from security.credentials import Credentials

VALID_DAYS = 365


def _create(
    name: str, issuer: Credentials | None, extension: x509.ExtensionType
) -> Credentials:
    """Create a key pair and its certificate. Without issuer, it signs itself."""
    key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)])
    now = dt.datetime.now(dt.UTC)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer.certificate.subject if issuer else subject)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now)
        .not_valid_after(now + dt.timedelta(days=VALID_DAYS))
        .add_extension(extension, critical=True)
        .sign(issuer.key if issuer else key, hashes.SHA256())
    )
    return Credentials(key, certificate, issuer.certificate if issuer else certificate)


def create_ca(name: str) -> Credentials:
    return _create(name, None, x509.BasicConstraints(ca=True, path_length=0))


def issue_server(name: str, ca: Credentials) -> Credentials:
    return _create(name, ca, x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]))


def issue_client(name: str, ca: Credentials) -> Credentials:
    return _create(name, ca, x509.ExtendedKeyUsage([ExtendedKeyUsageOID.CLIENT_AUTH]))
