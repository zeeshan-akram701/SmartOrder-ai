"""FastAPI entry point. Start with:  uvicorn app.main:app --reload"""

import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.errors import register_error_handlers

logger = logging.getLogger("smartorder")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    if settings.seed_on_startup:
        try:
            from app.db.session import get_sessionmaker
            from app.seed.load import seed

            with get_sessionmaker()() as db:
                # Safe to repeat: keeps the DB in step with data/catalogue.json + units.json
                seed(db)
        except Exception:  # noqa: BLE001
            logger.exception("Could not seed the catalogue. Did you run 'alembic upgrade head'?")
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="SmartOrder AI",
        version="0.1.0",
        description="Turns informal orders (text now; voice and image later) into reviewable drafts.",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def request_id(request: Request, call_next):
        # A short id on every request makes problems easy to trace in logs.
        rid = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        request.state.request_id = rid
        response = await call_next(request)
        response.headers["X-Request-ID"] = rid
        return response

    register_error_handlers(app)
    app.include_router(api_router)
    return app


app = create_app()
