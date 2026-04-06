from __future__ import annotations

import json

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Query, UploadFile, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.auth import require_admin_api_key
from app.database import get_db
from app.schemas import ImportResult, SiteModerationUpdate, SiteRead, SiteReportCreate, SiteUpdate, SitesEnvelope
from app.services.surveillance import surveillance_service

router = APIRouter(prefix="/sites", tags=["sites"])


@router.get("", response_model=SitesEnvelope)
async def list_sites(
    south: float | None = Query(default=None, ge=-90, le=90),
    west: float | None = Query(default=None, ge=-180, le=180),
    north: float | None = Query(default=None, ge=-90, le=90),
    east: float | None = Query(default=None, ge=-180, le=180),
    kinds: list[str] = Query(default_factory=list),
    search: str | None = Query(default=None, max_length=200),
    verified_only: bool = False,
    active_only: bool = True,
    limit: int = Query(default=1000, ge=1, le=5000),
    db: Session = Depends(get_db),
) -> SitesEnvelope:
    items, total = surveillance_service.list_sites(
        db,
        south=south,
        west=west,
        north=north,
        east=east,
        kinds=kinds or None,
        search=search,
        verified_only=verified_only,
        active_only=active_only,
        limit=limit,
    )
    return SitesEnvelope(items=[SiteRead.model_validate(item) for item in items], total=total)


@router.get("/nearby", response_model=SitesEnvelope)
async def nearby_sites(
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    radius_deg: float = Query(0.02, gt=0, le=1),
    kinds: list[str] = Query(default_factory=list),
    verified_only: bool = False,
    db: Session = Depends(get_db),
) -> SitesEnvelope:
    items = surveillance_service.nearby_sites(
        db,
        latitude=latitude,
        longitude=longitude,
        radius_deg=radius_deg,
        kinds=kinds or None,
        verified_only=verified_only,
    )
    return SitesEnvelope(items=[SiteRead.model_validate(item) for item in items], total=len(items))


@router.get("/{site_id}", response_model=SiteRead)
async def get_site(site_id: int, db: Session = Depends(get_db)) -> SiteRead:
    site = surveillance_service.get_site(db, site_id)
    if site is None:
        raise HTTPException(status_code=404, detail="site not found")
    return SiteRead.model_validate(site)


@router.post("", response_model=SiteRead, status_code=201)
async def submit_site_report(payload: SiteReportCreate, db: Session = Depends(get_db)) -> SiteRead:
    site = surveillance_service.create_public_report(db, payload)
    return SiteRead.model_validate(site)


@router.patch("/{site_id}", response_model=SiteRead, dependencies=[Depends(require_admin_api_key)])
async def update_site(site_id: int, payload: SiteUpdate, db: Session = Depends(get_db)) -> SiteRead:
    site = surveillance_service.get_site(db, site_id)
    if site is None:
        raise HTTPException(status_code=404, detail="site not found")
    updated = surveillance_service.update_site(db, site, payload)
    return SiteRead.model_validate(updated)


@router.post("/{site_id}/moderate", response_model=SiteRead, dependencies=[Depends(require_admin_api_key)])
async def moderate_site(site_id: int, payload: SiteModerationUpdate, db: Session = Depends(get_db)) -> SiteRead:
    site = surveillance_service.get_site(db, site_id)
    if site is None:
        raise HTTPException(status_code=404, detail="site not found")
    moderated = surveillance_service.moderate_site(db, site, payload)
    return SiteRead.model_validate(moderated)


@router.delete("/{site_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_admin_api_key)])
async def delete_site(site_id: int, db: Session = Depends(get_db)) -> None:
    site = surveillance_service.get_site(db, site_id)
    if site is None:
        raise HTTPException(status_code=404, detail="site not found")
    surveillance_service.delete_site(db, site)


@router.post("/import", response_model=ImportResult, dependencies=[Depends(require_admin_api_key)])
async def import_sites(
    format: str = Form(...),
    file: UploadFile | None = File(default=None),
    raw_text: str | None = Form(default=None),
    db: Session = Depends(get_db),
) -> ImportResult:
    if file is None and not raw_text:
        raise HTTPException(status_code=400, detail="upload a file or provide raw_text")
    text = raw_text or (await file.read()).decode("utf-8")
    try:
        if format.lower() == "csv":
            return surveillance_service.import_csv(db, text)
        if format.lower() == "geojson":
            return surveillance_service.import_geojson(db, text)
        raise HTTPException(status_code=400, detail="format must be csv or geojson")
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail=f"invalid json: {exc}") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/export/geojson")
async def export_geojson(
    kinds: list[str] = Query(default_factory=list),
    verified_only: bool = False,
    active_only: bool = True,
    db: Session = Depends(get_db),
) -> JSONResponse:
    items, _ = surveillance_service.list_sites(
        db,
        kinds=kinds or None,
        verified_only=verified_only,
        active_only=active_only,
        limit=5000,
    )
    payload = surveillance_service.export_geojson(items)
    return JSONResponse(content=payload)
