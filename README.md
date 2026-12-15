# Formula 1 back office

Client/server application to manage drivers, cars, tracks, races, tyres and race
results. Both programs communicate with a JSON protocol over blocking TCP
sockets.

## Install

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
alembic upgrade head
```

SQLite (`f1_test.db`) is used by default. Copy `.env.example` to `.env` to use
PostgreSQL.

## Run

Use one terminal for each program:

```powershell
python -m server
```

```powershell
python -m client
```

Both accept `--host` and `--port` (by default `127.0.0.1` and `5000`).

## Tests

```powershell
pytest
```

## Documentation

- [Architecture](docs/architecture.md)
- [Protocol](docs/protocol.md)
