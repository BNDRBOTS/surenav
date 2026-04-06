from __future__ import annotations

import asyncio
import json
import time
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import GeocodeCache
from app.schemas import GeocodeEnvelope, GeocodeResult


class GeocodingService:
    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._last_request_at = 0.0

    async def _wait_for_slot(self) -> None:
        async with self._lock:
            elapsed = time.monotonic() - self._last_request_at
            sleep_for = max(0.0, settings.nominatim_request_interval_seconds - elapsed)
            if sleep_for:
                await asyncio.sleep(sleep_for)
            self._last_request_at = time.monotonic()

    def _cache_key(self, namespace: str, payload: dict[str, Any]) -> str:
        normalized = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        return f"{namespace}:{normalized}"

    def _cached(self, db: Session, cache_key: str) -> GeocodeEnvelope | None:
        row = db.scalar(select(GeocodeCache).where(GeocodeCache.cache_key == cache_key))
        if row is None:
            return None
        return GeocodeEnvelope.model_validate(json.loads(row.payload_json))

    def _save(self, db: Session, cache_key: str, envelope: GeocodeEnvelope) -> None:
        payload = envelope.model_dump_json()
        row = db.scalar(select(GeocodeCache).where(GeocodeCache.cache_key == cache_key))
        if row is None:
            row = GeocodeCache(cache_key=cache_key, payload_json=payload)
            db.add(row)
        else:
            row.payload_json = payload
        db.commit()

    async def search(self, db: Session, query: str, limit: int = 5) -> GeocodeEnvelope:
        normalized_query = query.strip()
        if not normalized_query:
            return GeocodeEnvelope(items=[])

        cache_key = self._cache_key("search", {"q": normalized_query, "limit": limit})
        cached = self._cached(db, cache_key)
        if cached is not None:
            return cached

        await self._wait_for_slot()

        params = {
            "q": normalized_query,
            "format": "jsonv2",
            "limit": max(1, min(limit, 5)),
            "addressdetails": 0,
            "dedupe": 1,
        }
        headers = {"User-Agent": settings.nominatim_user_agent}
        async with httpx.AsyncClient(timeout=settings.request_timeout_seconds, headers=headers) as client:
            response = await client.get(f"{settings.nominatim_base_url}/search", params=params)
            response.raise_for_status()
            data = response.json()

        items = []
        for item in data:
            try:
                items.append(
                    GeocodeResult(
                        label=item.get("display_name", "").strip(),
                        latitude=float(item["lat"]),
                        longitude=float(item["lon"]),
                        importance=float(item.get("importance", 0.0) or 0.0),
                    )
                )
            except (KeyError, TypeError, ValueError):
                continue

        envelope = GeocodeEnvelope(items=items)
        self._save(db, cache_key, envelope)
        return envelope

    async def reverse(self, db: Session, latitude: float, longitude: float) -> GeocodeEnvelope:
        cache_key = self._cache_key("reverse", {"lat": round(latitude, 6), "lon": round(longitude, 6)})
        cached = self._cached(db, cache_key)
        if cached is not None:
            return cached

        await self._wait_for_slot()

        params = {
            "lat": latitude,
            "lon": longitude,
            "format": "jsonv2",
            "zoom": 18,
            "addressdetails": 0,
        }
        headers = {"User-Agent": settings.nominatim_user_agent}
        async with httpx.AsyncClient(timeout=settings.request_timeout_seconds, headers=headers) as client:
            response = await client.get(f"{settings.nominatim_base_url}/reverse", params=params)
            response.raise_for_status()
            data = response.json()

        label = data.get("display_name", "").strip()
        envelope = GeocodeEnvelope(
            items=[GeocodeResult(label=label, latitude=latitude, longitude=longitude)]
            if label
            else []
        )
        self._save(db, cache_key, envelope)
        return envelope


geocoding_service = GeocodingService()
