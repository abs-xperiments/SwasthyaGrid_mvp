"""SwasthyaGrid API application."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.routers import audit, auth, capacity, district, forecast, health, optimisation, simulator

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(name)s | %(message)s")

settings = get_settings()
logger = logging.getLogger("swasthyagrid")

API_DIR = Path(__file__).resolve().parents[1]


def _initialise_demo() -> None:
    """Apply migrations and seed the demo district if the database is empty.

    Idempotent: migrations are a no-op once applied, and seeding is skipped when
    any hospital already exists, so a restart never wipes a running demo.
    """
    from sqlalchemy import func, select

    from alembic import command
    from alembic.config import Config
    from app.db import session_scope
    from app.models import Hospital
    from app.seed.generator import seed_district

    cfg = Config(str(API_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(API_DIR / "alembic"))
    logger.info("AUTO_INIT_DEMO: applying migrations")
    command.upgrade(cfg, "head")

    with session_scope() as db:
        if db.scalar(select(func.count()).select_from(Hospital)):
            logger.info("AUTO_INIT_DEMO: database already seeded, leaving it alone")
            return
        logger.info("AUTO_INIT_DEMO: seeding demo district")
        counts = seed_district(db)
        logger.info("AUTO_INIT_DEMO: seeded %s", counts)


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.auto_init_demo:
        try:
            _initialise_demo()
        except Exception:
            # A failed init must not stop the API from serving; /ready reports
            # the database state so the problem is visible rather than silent.
            logger.exception("AUTO_INIT_DEMO failed; API will start anyway")
    yield


app = FastAPI(
    lifespan=lifespan,
    title="SwasthyaGrid API",
    version="0.1.0",
    description=(
        "Hospital capacity and resource optimisation for public hospitals. "
        "Operational decision support only: no diagnosis, no prescribing, no autonomous "
        "patient movement. Every recommendation requires authorised human approval."
    ),
    docs_url="/docs",
    openapi_url="/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
async def validation_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    """Consistent error envelope naming the offending fields."""
    return JSONResponse(
        status_code=422,
        content={
            "error": "validation_error",
            "detail": "The request could not be validated.",
            "fields": [
                {"field": ".".join(str(p) for p in e["loc"][1:]), "message": e["msg"]}
                for e in exc.errors()
            ],
        },
    )


API = "/api/v1"
app.include_router(health.router, prefix=API)
app.include_router(auth.router, prefix=API)
app.include_router(capacity.router, prefix=API)
app.include_router(forecast.router, prefix=API)
app.include_router(optimisation.router, prefix=API)
app.include_router(simulator.router, prefix=API)
app.include_router(district.router, prefix=API)
app.include_router(audit.router, prefix=API)


@app.get("/", include_in_schema=False)
def root() -> dict:
    return {
        "name": settings.app_name,
        "demo_mode": settings.demo_mode,
        "docs": "/docs",
        "health": f"{API}/health",
    }
