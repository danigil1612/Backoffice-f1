# Formula 1 back office

Client/server application to manage drivers, cars, tracks, races, tyres and race
results. Both programs use asyncio and communicate with a JSON
protocol over TCP, and the server attends many clients at the same time.

## Install

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
alembic upgrade head
```

SQLite (`f1_test.db`) is used by default. To use PostgreSQL, copy
`.env.example` to `.env`, set `ENVIRONMENT=development` and fill in
`DB_URL_DEVELOPMENT`.

## Run

Use one terminal for each program:

```powershell
python -m server
```

```powershell
python -m client
```

Both accept `--host` and `--port` (by default `127.0.0.1` and `5000`).

With the server running, this script connects 20 clients at once while another
one stays idle:

```powershell
python scripts/concurrent_clients.py 20
```

## Tests

```powershell
pytest
```

## Documentation

- [Architecture](docs/architecture.md)
- [Protocol](docs/protocol.md)
