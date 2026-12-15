# Secure communication

Every connection starts with a handshake: certificates authenticate both sides
and asymmetric cryptography delivers an AES key. Everything after it is
encrypted with that key. TLS and the `X-Content-Digest` header are not used
because the assignment requires them only for REST communication.

## Session establishment

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: TCP connection
    C->>S: session.open + client certificate + random challenge
    S->>S: Validate certificate with the CA
    alt Invalid certificate
        S-->>C: SECURITY_ERROR
        S-xC: Close connection
    else Valid certificate
        S->>S: Generate a random AES-256 key
        S->>S: Encrypt it with the client public key (RSA-OAEP)
        S->>S: Sign the client message and the encrypted key (RSA-PSS)
        S-->>C: Server certificate + encrypted key + signature
        C->>C: Validate certificate and signature
        C->>C: Decrypt the AES key with the client private key
        C->>S: Requests encrypted with AES-GCM
        S-->>C: Responses encrypted with AES-GCM
    end
```

A certificate is public, so showing it is not enough. The proof of identity is
being able to decrypt the AES key, which needs the private key. Someone with a
copied certificate cannot send any valid request.

The server proves its identity with the signature. It covers the random challenge
of the client, so a recorded answer from another session is rejected.

## Certificate validation

A certificate is accepted only if:

1. It was signed by the trusted CA.
2. The current date is inside its validity period.
3. Its Extended Key Usage is the expected one: `clientAuth` for clients and
   `serverAuth` for the server, so a client cannot pretend to be the server.

## Encrypted messages

Each message is sent as one line: `base64(nonce + ciphertext + tag) + "\n"`.

- **AES-256-GCM** gives confidentiality, and its tag detects any modification.
- The **nonce** is 12 random bytes, new in every message.
- The **associated data** is `<sender>:<message number>`. It is authenticated but
  not sent, because both sides can calculate it. A message that is repeated,
  reordered or returned to its sender fails to decrypt.
- If decryption fails, the connection is closed.

## Files

`python scripts/generate_certificates.py` creates the folder `certs`, which is
ignored by Git:

| File | Content |
|---|---|
| `ca.crt.pem` | Public certificate of the CA, used by both programs |
| `ca.p12` | Key of the CA; the programs do not need it |
| `server.p12` | Key and certificate of the server |
| `client1.p12`, `client2.p12` | Keys and certificates of the clients |
| `intruder.p12` | Client signed by a false CA, to demonstrate the rejection |

The `.p12` files are encrypted with the password given in the environment
variable `BACKOFFICE_P12_PASSWORD` or, if it does not exist, typed by the user.

## Known limits

- There is no certificate revocation: a certificate is valid until it expires.
- There is no forward secrecy: whoever steals a client private key can decrypt
  recorded sessions of that client. Ephemeral Diffie-Hellman would prevent it.
- The client has no time limit while it waits for the server.
- Every authenticated client can use all the operations.
- In a real product TLS would be the right choice. This protocol has an
  educational purpose.
