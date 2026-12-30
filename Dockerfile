FROM python:3.13-slim

COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /usr/local/bin/uv

WORKDIR /srv
ENV PATH="/srv/.venv/bin:$PATH" PYTHONUNBUFFERED=1 UV_LINK_MODE=copy

# Dependencies are installed before the code is copied, so code changes do not reinstall them.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-cache

COPY alembic.ini ./
COPY migrations ./migrations
COPY app ./app

RUN useradd --system appuser
USER appuser

EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && python -m app.seed && exec fastapi run app/main.py --port 8000"]
