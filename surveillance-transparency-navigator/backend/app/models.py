from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class SurveillanceSite(Base):
    __tablename__ = "surveillance_sites"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    label: Mapped[str] = mapped_column(String(200), default="")
    kind: Mapped[str] = mapped_column(String(64), index=True)
    latitude: Mapped[float] = mapped_column(Float, index=True)
    longitude: Mapped[float] = mapped_column(Float, index=True)
    severity: Mapped[int] = mapped_column(Integer, default=3)
    direction_deg: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    radius_m: Mapped[float] = mapped_column(Float, default=75.0)
    confidence: Mapped[int] = mapped_column(Integer, default=3)
    verified: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    verification_status: Mapped[str] = mapped_column(String(16), default="pending", index=True)
    verification_note: Mapped[str] = mapped_column(Text, default="")
    moderated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    source_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    external_ref: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_from_import: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    @property
    def verification_label(self) -> str:
        if self.verification_status:
            return self.verification_status
        return "verified" if self.verified else "pending"


class GeocodeCache(Base):
    __tablename__ = "geocode_cache"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cache_key: Mapped[str] = mapped_column(String(300), unique=True, index=True)
    payload_json: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


Index("idx_sites_bounds", SurveillanceSite.latitude, SurveillanceSite.longitude)
