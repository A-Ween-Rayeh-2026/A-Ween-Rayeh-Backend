# A Ween Rayeh Backend

FastAPI and PostgreSQL API for road and checkpoint conditions in Palestine.

## Install

Requires Python 3.13, Docker Desktop and uv (`python -m pip install uv`).

```bash
cp .env.example .env
python -m uv sync
docker compose up -d --wait
source .venv/Scripts/activate
alembic upgrade head
```

The other commands in this file need the virtual environment active. In PowerShell, activate it with
`.venv\Scripts\Activate.ps1`; on macOS or Linux, with `source .venv/bin/activate`.

Set your own `POSTGRES_PASSWORD` in `.env` before starting the database for the first time.

## Run

```bash
fastapi dev app/main.py
```

The API is at http://localhost:8000/api/v1 and its interactive documentation at http://localhost:8000/docs.

## Test and lint

The database must be running. Tests recreate a separate `ween_rayeh_test` database on every run and never
touch development data.

```bash
pytest
ruff check .
ruff format .
```

## Database migrations

Import new models in `app/models/__init__.py`, then generate a migration, read it, and apply it:

```bash
alembic revision --autogenerate -m "add cities"
alembic upgrade head
```

## Postman

Import both files in `postman/` and select the `A Ween Rayeh - local` environment.
