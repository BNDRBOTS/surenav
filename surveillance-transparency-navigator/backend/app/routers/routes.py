from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import RouteRequest, RouteResponse
from app.services.graph_cache import RouteAreaTooLargeError
from app.services.routing import routing_service

router = APIRouter(prefix="/routes", tags=["routes"])


@router.post("/compute", response_model=RouteResponse)
async def compute_route(payload: RouteRequest, db: Session = Depends(get_db)) -> RouteResponse:
    try:
        return routing_service.compute_routes(db, payload)
    except RouteAreaTooLargeError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"routing failed: {exc}") from exc
