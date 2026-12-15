# Architecture

```mermaid
flowchart LR
    subgraph Client process
        Menu[client/menu.py] --> Connection[client/connection.py]
    end
    subgraph Server process
        Tcp[server/tcp_server.py] --> Router[server/router.py]
        Router --> Services[server/services.py]
        Services --> Persistence[server/persistence]
        Persistence --> Database[(Database)]
    end
    Connection <-- "JSON lines over TCP" --> Tcp
```

`domain` (entities, validation and errors) and `protocol` (messages and framing)
are shared by both programs and depend on no external library. SQLAlchemy is
imported only inside `server/persistence`.

| Module | Responsibility |
|---|---|
| `tcp_server` | Sockets: accept, receive and send bytes |
| `router` | Bytes to request, request to service, result to response |
| `services` | Validation, business operations and transactions |
| `persistence` | Models, repositories and Unit of Work |

The server uses blocking sockets and attends one client at a time. Other clients
wait in the operating system queue until the current one disconnects.
