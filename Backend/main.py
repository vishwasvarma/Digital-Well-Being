"""FastAPI application entry point for the Digital Well-Being backend."""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from .database import init_db
from .routes import (
    analytics_routes,
    game_routes,
    physiology_routes,
    process_routes,
    report_routes,
    session_routes,
    settings_routes,
)
from .routes.analytics_routes import stress_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Digital Well-Being API",
    description="Local backend API for gaming monitoring and well-being analytics.",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/health")
def health():
    """Simple liveness check."""
    return {"status": "ok"}


app.include_router(process_routes.router)
app.include_router(game_routes.router)
app.include_router(session_routes.router)
app.include_router(analytics_routes.router)
app.include_router(stress_router)
app.include_router(report_routes.router)
app.include_router(settings_routes.router)
app.include_router(physiology_routes.router)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("Backend.main:app", host="127.0.0.1", port=8000, reload=False)