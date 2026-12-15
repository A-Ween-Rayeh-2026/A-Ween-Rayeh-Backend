# A Ween Rayeh Backend

FastAPI and PostgreSQL API for road and checkpoint conditions in Palestine.

## Install

Requires Python 3.13, Docker Desktop and uv (`python -m pip install uv`).

```bash
cp .env.example .env
python -m uv sync
docker compose up -d --wait
python -m uv run alembic upgrade head
```

Set your own `POSTGRES_PASSWORD` in `.env` before starting the database for the first time.

## Run

```bash
python -m uv run fastapi dev app/main.py
```

The API is at http://localhost:8000/api/v1 and its interactive documentation at http://localhost:8000/docs.

## Test and lint

The database must be running.

```bash
python -m uv run pytest
python -m uv run ruff check .
python -m uv run ruff format .
```

## Database migrations

Import new models in `app/models/__init__.py`, then generate a migration, read it, and apply it:

```bash
python -m uv run alembic revision --autogenerate -m "add cities"
python -m uv run alembic upgrade head
```

## Postman

Import both files in `postman/` and select the `A Ween Rayeh - local` environment.
