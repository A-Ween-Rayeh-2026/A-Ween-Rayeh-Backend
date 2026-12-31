# A Ween Rayeh Backend

FastAPI and PostgreSQL API for road and checkpoint conditions in Palestine.

## Run with Docker

For using the API without changing it. Requires only Docker Desktop.

Copy `.env.example` to `.env` and set your own `POSTGRES_PASSWORD` and `JWT_SECRET` in it. The secret
signs the admin sign-in tokens and needs at least 32 characters; make one with
`python -c "import secrets; print(secrets.token_hex(32))"`. Then run:

```bash
docker compose up -d --build --wait
```

This starts the database, applies the migrations, adds the starting cities and checkpoints, and starts the
API at http://localhost:8000/api/v1. Its interactive documentation is at http://localhost:8000/docs. Run the
same command after every `git pull`.

```bash
docker compose logs api
docker compose down
```

`down` stops everything and keeps the data. `down -v` also deletes the data.

## Develop

For changing the code. Requires Python 3.13, Docker Desktop and uv (`python -m pip install uv`). Create
`.env` as above, then:

```bash
python -m uv sync
source .venv/Scripts/activate
docker compose up -d --wait db
alembic upgrade head
python -m app.seed
fastapi dev app/main.py
```

In PowerShell, activate the environment with `.venv\Scripts\Activate.ps1`; on macOS or Linux, with
`source .venv/bin/activate`. Every command below needs it active.

Only the database runs in Docker here, and the API reloads when a file changes. If the Docker API is
running, stop it first with `docker compose stop api`, because both use port 8000.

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

## Starting data

`python -m app.seed` adds the cities and checkpoints in `app/seed/data/`. It skips any slug that already
exists, so it is safe to repeat and never overwrites an edit.

Positions come from OpenStreetMap, © OpenStreetMap contributors, under the
[ODbL](https://www.openstreetmap.org/copyright). The app must show this credit.

## Admin accounts

Admins cannot sign up through the API. Create the first one with the command below; it asks for the
password, which needs at least 12 characters.

```bash
docker compose exec api python -m app.create_admin admin@example.com
```

When developing without the Docker API, run `python -m app.create_admin admin@example.com` instead.
Signing in returns a JWT in an httpOnly cookie, valid for 8 hours. Signing out makes the token
useless on the server, not only in the browser. In production, set
`SESSION_COOKIE_SECURE=true` so the cookie is only sent over HTTPS.

## Postman

Import both files in `postman/` and select the `A Ween Rayeh - local` environment.
