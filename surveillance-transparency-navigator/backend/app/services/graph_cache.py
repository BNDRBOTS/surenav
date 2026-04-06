from __future__ import annotations

import logging
from collections import OrderedDict
from pathlib import Path

import osmnx as ox
from networkx import MultiDiGraph

from app.config import settings
from app.utils.geo import approximate_area_sqkm


logger = logging.getLogger(__name__)


class RouteAreaTooLargeError(ValueError):
    pass


class GraphCache:
    def __init__(self, cache_dir: Path, max_in_memory: int = 4) -> None:
        self.cache_dir = cache_dir
        self.max_in_memory = max_in_memory
        self._memory: OrderedDict[str, MultiDiGraph] = OrderedDict()
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _key(self, left: float, bottom: float, right: float, top: float, network_type: str) -> str:
        return f"{network_type}_{left:.4f}_{bottom:.4f}_{right:.4f}_{top:.4f}".replace("-", "m").replace(".", "_")

    def _path(self, key: str) -> Path:
        return self.cache_dir / f"{key}.graphml"

    def _touch(self, key: str, graph: MultiDiGraph) -> MultiDiGraph:
        self._memory[key] = graph
        self._memory.move_to_end(key)
        while len(self._memory) > self.max_in_memory:
            self._memory.popitem(last=False)
        return graph

    def load_or_create(self, left: float, bottom: float, right: float, top: float, network_type: str = "drive") -> tuple[MultiDiGraph, bool]:
        area_sqkm = approximate_area_sqkm(left, bottom, right, top)
        if area_sqkm > settings.max_route_area_sqkm:
            raise RouteAreaTooLargeError(
                f"route area {area_sqkm:.1f} km² exceeds configured maximum of {settings.max_route_area_sqkm:.1f} km²"
            )

        key = self._key(left, bottom, right, top, network_type)
        path = self._path(key)

        if key in self._memory:
            return self._touch(key, self._memory[key]), True

        if path.exists():
            graph = ox.load_graphml(path)
            return self._touch(key, graph), True

        logger.info("downloading_graph", extra={"key": key})
        graph = ox.graph_from_bbox((left, bottom, right, top), network_type=network_type, simplify=True)
        graph = ox.routing.add_edge_speeds(graph)
        graph = ox.routing.add_edge_travel_times(graph)
        ox.save_graphml(graph, path)
        return self._touch(key, graph), False


graph_cache = GraphCache(settings.graph_cache_dir)
