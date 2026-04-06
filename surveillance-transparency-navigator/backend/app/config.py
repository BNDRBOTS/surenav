from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="STN_",
        extra="ignore",
    )

    app_name: str = "Surveillance Transparency Navigator"
    api_prefix: str = "/api"
    log_level: str = "INFO"

    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:4173", "http://localhost:5173"])

    database_url: str = "sqlite:///./data/stn.db"
    data_dir: Path = Path("./data")
    graph_cache_dir: Path = Path("./data/graph-cache")

    default_center_lat: float = 39.5000
    default_center_lng: float = -98.3500
    default_zoom: float = 4.2

    nominatim_base_url: str = "https://nominatim.openstreetmap.org"
    nominatim_user_agent: str = "surveillance-transparency-navigator/2.0"
    nominatim_request_interval_seconds: float = 1.1
    request_timeout_seconds: float = 20.0

    admin_api_key: str = "dev-admin-key-change-me"
    rate_limit_window_seconds: int = 60
    rate_limit_requests: int = 240

    route_margin_km: float = 5.0
    max_route_area_sqkm: float = 1500.0
    default_corridor_m: float = 180.0
    default_exposure_radius_m: float = 220.0
    route_overlap_threshold: float = 0.9
    route_diversity_penalty: float = 0.75

    fastest_penalties: list[float] = Field(default_factory=lambda: [0.0])
    balanced_penalties: list[float] = Field(default_factory=lambda: [0.75, 1.0, 1.35])
    min_exposure_penalties: list[float] = Field(default_factory=lambda: [1.8, 2.8, 4.0])

    allowed_kinds: list[str] = Field(
        default_factory=lambda: [
            "alpr",
            "cctv",
            "traffic_camera",
            "facial_recognition",
            "drone",
            "gunshot_detector",
            "cell_site_simulator",
            "checkpoint",
            "other",
        ]
    )
    allowed_profiles: list[Literal["fastest", "balanced", "minimum_exposure"]] = Field(
        default_factory=lambda: ["fastest", "balanced", "minimum_exposure"]
    )

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.graph_cache_dir.mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_dirs()
