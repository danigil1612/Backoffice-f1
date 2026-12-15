# Architecture

```mermaid
flowchart LR
    C1[Client 1] <-- "AES-GCM" --> Security
    C2[Client 2] <-- "AES-GCM" --> Security
    C3[Client N] <-- "AES-GCM" --> Security
    subgraph Server process
        Security["security<br/>handshake and encryption"] <--> Loop
        Loop["Event loop<br/>tcp_server.py<br/>one task per client"]
        Loop -- "received line" --> Threads
        Threads -- "response line" --> Loop
        subgraph Threads["Pool of 5 threads"]
            Router[router.py] --> Services[services.py]
            Services --> Persistence[persistence]
        end
    end
    Persistence --> Database[(Database)]
```

`domain` (entities, validation and errors) and `protocol` (messages and framing)
are shared by both programs and depend on no external library. `security` is also
shared and is the only package that uses `cryptography`. SQLAlchemy is
imported only inside `server/persistence`.

| Module | Responsibility |
|---|---|
| `protocol/stream` | Read, write and close: complete messages over asyncio streams |
| `security/credentials` | Load the own credentials and validate certificates |
| `security/handshake` | Authenticate both sides and share the AES key |
| `security/secure_stream` | Same interface as `protocol/stream`, with encryption |
| `security/authority` | Create the CA and issue certificates |
| `server/tcp_server` | Connections: one task per client, timeouts and shutdown |
| `server/router` | Bytes to request, request to service, result to response |
| `server/services` | Validation, business operations and transactions |
| `server/persistence` | Models, repositories and Unit of Work |
| `client/menu` | User interface; `input()` runs in a thread because it blocks |
| `client/connection` | Sends one request and waits for its response |

## Changes from v3.0.0

The new `security` package was added between the network and the router. The
router, services, validation and persistence are the same. See
[Secure communication](security.md).

## Database access

SQLAlchemy is synchronous. If a task called it directly, the event loop could
not attend any other client until the query finished. The router therefore runs
in a pool of threads with `loop.run_in_executor()`.

Measured with 20 clients and a simulated query of 100 ms:

| | Total time | Longest time with the event loop frozen |
|---|---|---|
| Direct call in the event loop | 2.01 s | 1998 ms |
| Pool of 5 threads | 0.40 s | 9 ms |

The pool has 5 threads because the SQLAlchemy connection pool also keeps 5
connections; extra requests wait in the queue of the executor. Every operation
creates its own Unit of Work, so threads never share a session. SQLite allows
only one writer at a time, and the others wait for up to 30 seconds.

Asynchronous SQLAlchemy was not adopted: it would need another driver and
changes in services and repositories, and the pool already keeps the event loop
free.

## Connection lifecycle

1. `asyncio.start_server()` accepts the connection and creates its task.
2. The task authenticates the client, who has 10 seconds to complete the
   handshake.
3. It reads a message, processes it and writes the response, in a loop.
4. The loop ends when the client disconnects, sends a message that is too long or
   altered, loses the connection or is idle for 10 minutes.
5. `finally` always closes the connection, whatever the reason.

An error in one client ends only its own task. When the server stops (Ctrl+C),
it stops accepting clients and cancels their tasks.

The server uses `SelectorEventLoop`. The default loop on Windows stops accepting
clients when one of them resets the connection while it is being accepted. The
selector loop is limited to about 500 simultaneous connections on Windows, which
is enough for this application.
