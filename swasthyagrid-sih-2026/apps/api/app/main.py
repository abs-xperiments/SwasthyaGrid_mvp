"""SwasthyaGrid API application."""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.routers import audit, auth, capacity, district, forecast, health, optimisation, simulator

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(name)s | %(message)s")

settings = get_settings()

app = FastAPI(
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
