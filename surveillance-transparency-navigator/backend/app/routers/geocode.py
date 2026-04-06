from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import GeocodeEnvelope
from app.services.geocoding import geocoding_service

router = APIRouter(prefix="/geocode", tags=["geocode"])


@router.get("/search", response_model=GeocodeEnvelope)
async def geocode_search(
    q: str = Query(..., min_length=2, max_length=250),
    limit: int = Query(5, ge=1, le=5),
    db: Session = Depends(get_db),
) -> GeocodeEnvelope:
    try:
        return await geocoding_service.search(db, q, limit)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"geocoding failed: {exc}") from exc


@router.get("/reverse", response_model=GeocodeEnvelope)
async def reverse_geocode(
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    db: Session = Depends(get_db),
) -> GeocodeEnvelope:
    try:
        return await geocoding_service.reverse(db, latitude, longitude)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"reverse geocoding failed: {exc}") from exc
