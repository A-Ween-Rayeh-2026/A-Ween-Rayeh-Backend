from fastapi import FastAPI

from app.routers import health

API_PREFIX = "/api/v1"

app = FastAPI(title="A Ween Rayeh API", version="0.1.0")
app.include_router(health.router, prefix=API_PREFIX)
