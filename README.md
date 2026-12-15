# Formula 1 back office

Console application to manage drivers, cars, tracks, races, tyres and race
results. The user interface, the operations and the database access run in the
same process.

## Run

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
alembic upgrade head
python -m console
```

SQLite (`f1_test.db`) is used by default. Copy `.env.example` to `.env` to use
PostgreSQL.

## Tests

```powershell
pytest
```

## Structure

| Path | Responsibility |
|---|---|
| `src/console` | Menu and operations |
| `src/domain/models.py` | SQLAlchemy models |
| `src/domain/repositories.py` | Repositories and Unit of Work |
| `alembic` | Database migrations |
