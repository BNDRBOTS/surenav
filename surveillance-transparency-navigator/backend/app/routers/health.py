from __future__ import annotations

from fastapi import APIRouter

from app.config import settings
from app.schemas import Coordinate, HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        default_center=Coordinate(latitude=settings.default_center_lat, longitude=settings.default_center_lng),
        default_zoom=settings.default_zoom,
    )
