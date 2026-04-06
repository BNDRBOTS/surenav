from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.models import SurveillanceSite
from app.schemas import ImportErrorRow, ImportResult, SiteCreate, SiteModerationUpdate, SiteRead, SiteReportCreate, SiteUpdate


class SurveillanceService:
    def _verified_condition(self):
        return or_(SurveillanceSite.verification_status == "verified", SurveillanceSite.verified.is_(True))

    def list_sites(
        self,
        db: Session,
        *,
        south: float | None = None,
        west: float | None = None,
        north: float | None = None,
        east: float | None = None,
        kinds: list[str] | None = None,
        search: str | None = None,
        verified_only: bool = False,
        active_only: bool = True,
        limit: int = 1000,
    ) -> tuple[list[SurveillanceSite], int]:
        conditions = []
        if active_only:
            conditions.append(SurveillanceSite.active.is_(True))
        if verified_only:
            conditions.append(self._verified_condition())
        if kinds:
            conditions.append(SurveillanceSite.kind.in_(kinds))
        if search:
            pattern = f"%{search.strip()}%"
            conditions.append(or_(SurveillanceSite.label.ilike(pattern), SurveillanceSite.notes.ilike(pattern)))
        if None not in (south, west, north, east):
            conditions.append(
                and_(
                    SurveillanceSite.latitude >= south,
                    SurveillanceSite.latitude <= north,
                    SurveillanceSite.longitude >= west,
                    SurveillanceSite.longitude <= east,
                )
            )

        query = select(SurveillanceSite)
        count_query = select(func.count()).select_from(SurveillanceSite)
        if conditions:
            query = query.where(and_(*conditions))
            count_query = count_query.where(and_(*conditions))

        query = query.order_by(
            self._verified_condition().desc(),
            SurveillanceSite.updated_at.desc(),
        ).limit(max(1, min(limit, 5000)))
        items = list(db.scalars(query))
        total = db.scalar(count_query) or 0
        return items, total

    def get_site(self, db: Session, site_id: int) -> SurveillanceSite | None:
        return db.get(SurveillanceSite, site_id)

    def _apply_site_payload(self, site: SurveillanceSite, payload: SiteCreate | SiteUpdate) -> SurveillanceSite:
        for field, value in payload.model_dump(exclude_unset=True).items():
            if field == "verification_status":
                site.verification_status = value
                site.verified = value == "verified"
                if value in {"verified", "rejected"}:
                    site.moderated_at = datetime.now(timezone.utc)
            elif field == "verification_note":
                site.verification_note = value or ""
            else:
                setattr(site, field, value)
        return site

    def create_site(self, db: Session, payload: SiteCreate, *, created_from_import: bool = False) -> SurveillanceSite:
        data = payload.model_dump()
        data["verified"] = payload.verification_status == "verified"
        data["verification_note"] = data.get("verification_note", "") if "verification_note" in data else ""
        site = SurveillanceSite(**data, created_from_import=created_from_import)
        if site.verified:
            site.moderated_at = datetime.now(timezone.utc)
        db.add(site)
        db.commit()
        db.refresh(site)
        return site

    def create_public_report(self, db: Session, payload: SiteReportCreate) -> SurveillanceSite:
        site = SurveillanceSite(
            **payload.model_dump(),
            verified=False,
            verification_status="pending",
            verification_note="Awaiting review",
            active=True,
            created_from_import=False,
        )
        db.add(site)
        db.commit()
        db.refresh(site)
        return site

    def update_site(self, db: Session, site: SurveillanceSite, payload: SiteUpdate) -> SurveillanceSite:
        self._apply_site_payload(site, payload)
        db.add(site)
        db.commit()
        db.refresh(site)
        return site

    def moderate_site(self, db: Session, site: SurveillanceSite, payload: SiteModerationUpdate) -> SurveillanceSite:
        site.verification_status = payload.verification_status
        site.verification_note = payload.verification_note.strip()
        site.verified = payload.verification_status == "verified"
        site.moderated_at = datetime.now(timezone.utc)
        db.add(site)
        db.commit()
        db.refresh(site)
        return site

    def delete_site(self, db: Session, site: SurveillanceSite) -> None:
        db.delete(site)
        db.commit()

    def nearby_sites(
        self,
        db: Session,
        *,
        latitude: float,
        longitude: float,
        radius_deg: float = 0.02,
        kinds: list[str] | None = None,
        verified_only: bool = False,
    ) -> list[SurveillanceSite]:
        south = latitude - radius_deg
        north = latitude + radius_deg
        west = longitude - radius_deg
        east = longitude + radius_deg
        items, _ = self.list_sites(
            db,
            south=south,
            west=west,
            north=north,
            east=east,
            kinds=kinds,
            verified_only=verified_only,
            limit=1000,
        )
        return items

    def _coerce_bool(self, value: Any, default: bool) -> bool:
        if value is None or value == "":
            return default
        if isinstance(value, bool):
            return value
        return str(value).strip().lower() in {"1", "true", "yes", "y"}

    def _coerce_status(self, row: dict[str, Any]) -> str:
        raw_status = row.get("verification_status")
        if raw_status not in (None, ""):
            normalized = str(raw_status).strip().lower()
            if normalized in {"pending", "verified", "rejected"}:
                return normalized
        return "verified" if self._coerce_bool(row.get("verified"), False) else "pending"

    def _normalize_row(self, row: dict[str, Any]) -> SiteCreate:
        payload = {
            "label": row.get("label", "") or "",
            "kind": row.get("kind", ""),
            "latitude": float(row.get("latitude")),
            "longitude": float(row.get("longitude")),
            "severity": int(row.get("severity", 3) or 3),
            "direction_deg": float(row["direction_deg"]) if row.get("direction_deg") not in (None, "") else None,
            "radius_m": float(row.get("radius_m", 75) or 75),
            "confidence": int(row.get("confidence", 3) or 3),
            "verification_status": self._coerce_status(row),
            "active": self._coerce_bool(row.get("active"), True),
            "source_url": row.get("source_url") or None,
            "notes": row.get("notes", "") or "",
            "external_ref": row.get("external_ref") or None,
        }
        return SiteCreate.model_validate(payload)

    def _upsert_site(self, db: Session, payload: SiteCreate) -> tuple[str, SurveillanceSite]:
        existing = None
        if payload.external_ref:
            existing = db.scalar(select(SurveillanceSite).where(SurveillanceSite.external_ref == payload.external_ref))
        if existing is None:
            existing = db.scalar(
                select(SurveillanceSite).where(
                    SurveillanceSite.kind == payload.kind,
                    SurveillanceSite.latitude == payload.latitude,
                    SurveillanceSite.longitude == payload.longitude,
                    SurveillanceSite.label == payload.label,
                )
            )

        if existing is None:
            created = self.create_site(db, payload, created_from_import=True)
            return "inserted", created

        update = SiteUpdate.model_validate(payload.model_dump())
        updated = self.update_site(db, existing, update)
        return "updated", updated

    def import_csv(self, db: Session, raw_text: str) -> ImportResult:
        reader = csv.DictReader(io.StringIO(raw_text))
        inserted = updated = skipped = 0
        errors: list[ImportErrorRow] = []

        for row_number, row in enumerate(reader, start=2):
            try:
                payload = self._normalize_row(row)
                result, _ = self._upsert_site(db, payload)
                if result == "inserted":
                    inserted += 1
                else:
                    updated += 1
            except Exception as exc:
                skipped += 1
                errors.append(ImportErrorRow(row=row_number, reason=str(exc)))

        return ImportResult(inserted=inserted, updated=updated, skipped=skipped, errors=errors)

    def import_geojson(self, db: Session, raw_text: str) -> ImportResult:
        document = json.loads(raw_text)
        if document.get("type") != "FeatureCollection":
            raise ValueError("GeoJSON must be a FeatureCollection")

        inserted = updated = skipped = 0
        errors: list[ImportErrorRow] = []

        features = document.get("features") or []
        for row_number, feature in enumerate(features, start=1):
            try:
                geometry = feature.get("geometry") or {}
                if geometry.get("type") != "Point":
                    raise ValueError("Only Point geometries are supported")
                coordinates = geometry.get("coordinates") or []
                if len(coordinates) < 2:
                    raise ValueError("Point geometry is missing coordinates")

                props = feature.get("properties") or {}
                payload = self._normalize_row(
                    {
                        "label": props.get("label", ""),
                        "kind": props.get("kind", ""),
                        "latitude": coordinates[1],
                        "longitude": coordinates[0],
                        "severity": props.get("severity", 3),
                        "direction_deg": props.get("direction_deg"),
                        "radius_m": props.get("radius_m", 75),
                        "confidence": props.get("confidence", 3),
                        "verification_status": props.get("verification_status"),
                        "verified": props.get("verified", False),
                        "active": props.get("active", True),
                        "source_url": props.get("source_url"),
                        "notes": props.get("notes", ""),
                        "external_ref": props.get("external_ref"),
                    }
                )
                result, _ = self._upsert_site(db, payload)
                if result == "inserted":
                    inserted += 1
                else:
                    updated += 1
            except Exception as exc:
                skipped += 1
                errors.append(ImportErrorRow(row=row_number, reason=str(exc)))

        return ImportResult(inserted=inserted, updated=updated, skipped=skipped, errors=errors)

    def export_geojson(self, items: list[SurveillanceSite]) -> dict[str, Any]:
        return {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {
                        "type": "Point",
                        "coordinates": [site.longitude, site.latitude],
                    },
                    "properties": {
                        "id": site.id,
                        "label": site.label,
                        "kind": site.kind,
                        "severity": site.severity,
                        "direction_deg": site.direction_deg,
                        "radius_m": site.radius_m,
                        "confidence": site.confidence,
                        "verified": site.verified,
                        "verification_status": site.verification_status or ("verified" if site.verified else "pending"),
                        "verification_note": site.verification_note,
                        "active": site.active,
                        "source_url": site.source_url,
                        "notes": site.notes,
                        "external_ref": site.external_ref,
                    },
                }
                for site in items
            ],
        }


surveillance_service = SurveillanceService()
