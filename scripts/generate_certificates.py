"""Create the CA and the certificates of the server and the clients.

Keys are stored in PKCS#12 files protected with a password. The folder "certs"
is ignored by Git because private keys must never be published.
"""

from pathlib import Path

from cryptography.hazmat.primitives.serialization import (
    BestAvailableEncryption,
    Encoding,
    pkcs12,
)

from security.authority import create_ca, issue_client, issue_server
from security.credentials import read_password

FOLDER = Path("certs")


def main() -> None:
    password = read_password()
    ca = create_ca("F1 Back Office CA")
    # Same name as the real CA, but with another key: its signature is not valid.
    false_ca = create_ca("F1 Back Office CA")
    all_credentials = {
        "ca": ca,
        "server": issue_server("server", ca),
        "client1": issue_client("client1", ca),
        "client2": issue_client("client2", ca),
        "intruder": issue_client("intruder", false_ca),
    }

    FOLDER.mkdir(exist_ok=True)
    (FOLDER / "ca.crt.pem").write_bytes(ca.certificate.public_bytes(Encoding.PEM))
    for name, credentials in all_credentials.items():
        content = pkcs12.serialize_key_and_certificates(
            name.encode(),
            credentials.key,
            credentials.certificate,
            None,
            BestAvailableEncryption(password),
        )
        (FOLDER / f"{name}.p12").write_bytes(content)
        print(f"Created {FOLDER / name}.p12")


if __name__ == "__main__":
    main()
