from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import init_db
from app.middleware.rate_limit import RateLimitMiddleware
from app.routers.geocode import router as geocode_router
from app.routers.health import router as health_router
from app.routers.routes import router as routes_router
from app.routers.sites import router as sites_router


logging.basicConfig(level=getattr(logging, settings.log_level.upper(), logging.INFO))
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    logger.info("database_ready")
    yield


app = FastAPI(title=settings.app_name, version="2.0.0", lifespan=lifespan)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
    allow_credentials=True,
)

app.include_router(health_router, prefix=settings.api_prefix)
app.include_router(geocode_router, prefix=settings.api_prefix)
app.include_router(sites_router, prefix=settings.api_prefix)
app.include_router(routes_router, prefix=settings.api_prefix)
