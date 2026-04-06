from __future__ import annotations

import math
from typing import Iterable

from shapely.geometry import LineString


EARTH_RADIUS_M = 6_371_000.0


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    lat1_r = math.radians(lat1)
    lat2_r = math.radians(lat2)
    d_lat = math.radians(lat2 - lat1)
    d_lon = math.radians(lon2 - lon1)
    a = math.sin(d_lat / 2) ** 2 + math.cos(lat1_r) * math.cos(lat2_r) * math.sin(d_lon / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(a))


def midpoint(lat1: float, lon1: float, lat2: float, lon2: float) -> tuple[float, float]:
    return (lat1 + lat2) / 2.0, (lon1 + lon2) / 2.0


def bounds_for_points(points: Iterable[tuple[float, float]], pad_deg: float = 0.0) -> tuple[float, float, float, float]:
    latitudes = [lat for lat, _ in points]
    longitudes = [lng for _, lng in points]
    return (
        min(longitudes) - pad_deg,
        min(latitudes) - pad_deg,
        max(longitudes) + pad_deg,
        max(latitudes) + pad_deg,
    )


def approximate_area_sqkm(left: float, bottom: float, right: float, top: float) -> float:
    height_m = haversine_m(bottom, left, top, left)
    width_m = haversine_m((bottom + top) / 2.0, left, (bottom + top) / 2.0, right)
    return (height_m * width_m) / 1_000_000.0


def merge_lines(coords: list[list[tuple[float, float]]]) -> list[tuple[float, float]]:
    merged: list[tuple[float, float]] = []
    for segment in coords:
        if not segment:
            continue
        if not merged:
            merged.extend(segment)
            continue
        if merged[-1] == segment[0]:
            merged.extend(segment[1:])
        else:
            merged.extend(segment)
    return merged


def linestring_bounds(coords: list[tuple[float, float]]) -> tuple[float, float, float, float]:
    if not coords:
        return (-180.0, -90.0, 180.0, 90.0)
    line = LineString([(lng, lat) for lat, lng in coords])
    min_x, min_y, max_x, max_y = line.bounds
    return min_x, min_y, max_x, max_y
