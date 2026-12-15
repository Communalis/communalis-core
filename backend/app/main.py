from fastapi import FastAPI

from backend.app.api.routes import ask, health
from backend.app.core.config import settings


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
)

app.include_router(health.router)
app.include_router(ask.router)
