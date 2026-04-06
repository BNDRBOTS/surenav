from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from statistics import median
from typing import Iterable

import networkx as nx
import osmnx as ox
from pyproj import Transformer
from shapely.geometry import LineString, Point
from sqlalchemy.orm import Session

from app.config import settings
from app.models import SurveillanceSite
from app.schemas import Bounds, RouteRequest, RouteResponse, RouteSummary, SiteRead
from app.services.graph_cache import graph_cache
from app.services.surveillance import surveillance_service
from app.utils.geo import bounds_for_points, haversine_m, linestring_bounds, merge_lines


logger = logging.getLogger(__name__)


KIND_WEIGHTS = {
    "alpr": 1.30,
    "facial_recognition": 1.25,
    "cell_site_simulator": 1.35,
    "checkpoint": 1.20,
    "traffic_camera": 1.0,
    "cctv": 0.9,
    "drone": 1.1,
    "gunshot_detector": 0.85,
    "other": 0.75,
}


@dataclass
class RouteMetrics:
    nodes: list[int]
    coords_latlng: list[tuple[float, float]]
    duration_s: float
    distance_m: float
    exposure_score: float
    encountered_sites: list[SurveillanceSite]
    warnings: list[str]
    overlap_ratio: float = 0.0


class RoutingService:
    def _expanded_bbox(self, request: RouteRequest) -> tuple[float, float, float, float]:
        origin = request.origin
        destination = request.destination
        origin_to_destination = haversine_m(origin.latitude, origin.longitude, destination.latitude, destination.longitude)
        margin_deg = max(0.03, settings.route_margin_km / 111.0, origin_to_destination / 111_000.0 * 0.08)
        left, bottom, right, top = bounds_for_points(
            [(origin.latitude, origin.longitude), (destination.latitude, destination.longitude)],
            pad_deg=margin_deg,
        )
        return left, bottom, right, top

    def _site_query_bounds(self, left: float, bottom: float, right: float, top: float, radius_m: float) -> tuple[float, float, float, float]:
        pad_deg = max(0.002, radius_m / 111_000.0)
        return left - pad_deg, bottom - pad_deg, right + pad_deg, top + pad_deg

    def _project_site_points(self, sites: Iterable[SurveillanceSite], target_crs: str) -> list[tuple[SurveillanceSite, Point]]:
        transformer = Transformer.from_crs("EPSG:4326", target_crs, always_xy=True)
        projected: list[tuple[SurveillanceSite, Point]] = []
        for site in sites:
            x, y = transformer.transform(site.longitude, site.latitude)
            projected.append((site, Point(x, y)))
        return projected

    def _edge_geometry(self, graph: nx.MultiDiGraph, u: int, v: int, key: int) -> LineString:
        data = graph.edges[u, v, key]
        geometry = data.get("geometry")
        if geometry is not None:
            return geometry
        return LineString(
            [
                (graph.nodes[u]["x"], graph.nodes[u]["y"]),
                (graph.nodes[v]["x"], graph.nodes[v]["y"]),
            ]
        )

    def _edge_bearing_deg(self, geometry: LineString) -> float:
        start_x, start_y = geometry.coords[0]
        end_x, end_y = geometry.coords[-1]
        bearing = math.degrees(math.atan2(end_x - start_x, end_y - start_y))
        return (bearing + 360.0) % 360.0

    def _angular_difference(self, left: float, right: float) -> float:
        diff = abs(left - right) % 360.0
        return min(diff, 360.0 - diff)

    def _direction_factor(self, site: SurveillanceSite, geometry: LineString) -> float:
        if site.direction_deg is None:
            return 1.0
        diff = self._angular_difference(float(site.direction_deg), self._edge_bearing_deg(geometry))
        cosine_scaled = (math.cos(math.radians(diff)) + 1.0) / 2.0
        return 0.45 + (cosine_scaled * 0.75)

    def _effective_radius(self, site: SurveillanceSite, corridor_m: float, exposure_radius_m: float) -> float:
        return max(float(site.radius_m), exposure_radius_m, corridor_m)

    def _site_edge_penalty(
        self,
        *,
        site: SurveillanceSite,
        geometry: LineString,
        point: Point,
        corridor_m: float,
        exposure_radius_m: float,
    ) -> float:
        distance_m = geometry.distance(point)
        effective_radius = self._effective_radius(site, corridor_m, exposure_radius_m)
        if distance_m > effective_radius:
            return 0.0

        severity_factor = 0.65 + (site.severity * 0.2)
        confidence_factor = 0.55 + (site.confidence * 0.15)
        kind_factor = KIND_WEIGHTS.get(site.kind, 1.0)
        proximity_decay = ((effective_radius - distance_m) / effective_radius) ** 2
        corridor_factor = 1.35 if distance_m <= max(float(site.radius_m), corridor_m) else 1.0
        direction_factor = self._direction_factor(site, geometry)
        return 90.0 * kind_factor * severity_factor * confidence_factor * proximity_decay * corridor_factor * direction_factor

    def _compute_edge_penalties(
        self,
        projected_graph: nx.MultiDiGraph,
        projected_sites: list[tuple[SurveillanceSite, Point]],
        avoid_kinds: set[str],
        corridor_m: float,
        exposure_radius_m: float,
        lambda_penalty: float,
        overlapped_edges: set[tuple[int, int, int]] | None = None,
        overlap_penalty: float = 0.0,
    ) -> dict[tuple[int, int, int], float]:
        penalties: dict[tuple[int, int, int], float] = {}
        overlapped_edges = overlapped_edges or set()

        for u, v, key, data in projected_graph.edges(keys=True, data=True):
            base_time = float(data.get("travel_time", max(data.get("length", 1.0) / 13.0, 1.0)))
            geometry = self._edge_geometry(projected_graph, u, v, key)
            edge_penalty = 0.0

            if lambda_penalty > 0.0:
                for site, point in projected_sites:
                    if site.kind not in avoid_kinds:
                        continue
                    edge_penalty += self._site_edge_penalty(
                        site=site,
                        geometry=geometry,
                        point=point,
                        corridor_m=corridor_m,
                        exposure_radius_m=exposure_radius_m,
                    ) * lambda_penalty

            if (u, v, key) in overlapped_edges and overlap_penalty > 0.0:
                edge_penalty += base_time * overlap_penalty

            penalties[(u, v, key)] = base_time + edge_penalty

        return penalties

    def _apply_weights(self, graph: nx.MultiDiGraph, projected_graph: nx.MultiDiGraph, penalties: dict[tuple[int, int, int], float]) -> None:
        for u, v, key, data in graph.edges(keys=True, data=True):
            if (u, v, key) not in penalties:
                continue
            weight = penalties[(u, v, key)]
            data["navigator_weight"] = weight
            projected_graph.edges[u, v, key]["navigator_weight"] = weight

    def _route_coords(self, graph: nx.MultiDiGraph, nodes: list[int]) -> list[tuple[float, float]]:
        segments: list[list[tuple[float, float]]] = []
        for u, v in zip(nodes[:-1], nodes[1:]):
            edge_options = graph.get_edge_data(u, v)
            if not edge_options:
                continue
            key = min(edge_options.keys(), key=lambda k: float(edge_options[k].get("navigator_weight", edge_options[k].get("travel_time", 1.0))))
            edge = edge_options[key]
            geometry = edge.get("geometry")
            if geometry is not None:
                segments.append([(lat, lng) for lng, lat in geometry.coords])
            else:
                segments.append(
                    [
                        (graph.nodes[u]["y"], graph.nodes[u]["x"]),
                        (graph.nodes[v]["y"], graph.nodes[v]["x"]),
                    ]
                )
        return merge_lines(segments)

    def _projected_route_line(self, projected_graph: nx.MultiDiGraph, nodes: list[int]) -> LineString:
        projected_segments: list[list[tuple[float, float]]] = []
        for u, v in zip(nodes[:-1], nodes[1:]):
            projected_edge_options = projected_graph.get_edge_data(u, v)
            if not projected_edge_options:
                continue
            key = min(
                projected_edge_options.keys(),
                key=lambda k: float(projected_edge_options[k].get("navigator_weight", projected_edge_options[k].get("travel_time", 1.0))),
            )
            geometry = self._edge_geometry(projected_graph, u, v, key)
            projected_segments.append(list(geometry.coords))
        flat: list[tuple[float, float]] = []
        for segment in projected_segments:
            if not flat:
                flat.extend(segment)
            elif flat[-1] == segment[0]:
                flat.extend(segment[1:])
            else:
                flat.extend(segment)
        return LineString(flat) if flat else LineString()

    def _edge_set_for_nodes(self, graph: nx.MultiDiGraph, nodes: list[int]) -> set[tuple[int, int, int]]:
        edges: set[tuple[int, int, int]] = set()
        for u, v in zip(nodes[:-1], nodes[1:]):
            edge_options = graph.get_edge_data(u, v)
            if not edge_options:
                continue
            key = min(edge_options.keys(), key=lambda k: float(edge_options[k].get("navigator_weight", edge_options[k].get("travel_time", 1.0))))
            edges.add((u, v, key))
        return edges

    def _max_overlap_ratio(self, candidate_edges: set[tuple[int, int, int]], existing_edge_sets: list[set[tuple[int, int, int]]]) -> float:
        if not candidate_edges or not existing_edge_sets:
            return 0.0
        overlaps = [len(candidate_edges & existing) / max(1, len(candidate_edges)) for existing in existing_edge_sets]
        return max(overlaps, default=0.0)

    def _route_duration_distance_exposure(
        self,
        graph: nx.MultiDiGraph,
        projected_graph: nx.MultiDiGraph,
        nodes: list[int],
        projected_sites: list[tuple[SurveillanceSite, Point]],
        corridor_m: float,
        exposure_radius_m: float,
        avoid_kinds: set[str],
    ) -> tuple[float, float, float, list[SurveillanceSite]]:
        duration_s = 0.0
        distance_m = 0.0
        exposure_score = 0.0

        for u, v in zip(nodes[:-1], nodes[1:]):
            edge_options = graph.get_edge_data(u, v)
            projected_options = projected_graph.get_edge_data(u, v)
            if not edge_options or not projected_options:
                continue
            key = min(edge_options.keys(), key=lambda k: float(edge_options[k].get("navigator_weight", edge_options[k].get("travel_time", 1.0))))
            edge = edge_options[key]
            geometry = self._edge_geometry(projected_graph, u, v, key)
            duration_s += float(edge.get("travel_time", max(edge.get("length", 1.0) / 13.0, 1.0)))
            distance_m += float(edge.get("length", 0.0))

            for site, point in projected_sites:
                if site.kind not in avoid_kinds:
                    continue
                exposure_score += self._site_edge_penalty(
                    site=site,
                    geometry=geometry,
                    point=point,
                    corridor_m=corridor_m,
                    exposure_radius_m=exposure_radius_m,
                ) / 90.0

        route_line = self._projected_route_line(projected_graph, nodes)
        encountered: list[SurveillanceSite] = []
        seen_ids: set[int] = set()
        if not route_line.is_empty:
            for site, point in projected_sites:
                if site.kind not in avoid_kinds:
                    continue
                if point.distance(route_line) <= max(corridor_m, float(site.radius_m)) and site.id not in seen_ids:
                    encountered.append(site)
                    seen_ids.add(site.id)

        return duration_s, distance_m, exposure_score, encountered

    def _serialize_bounds(self, left: float, bottom: float, right: float, top: float) -> Bounds:
        return Bounds(south=bottom, west=left, north=top, east=right)

    def _objective_order(self, request: RouteRequest) -> list[str]:
        if not request.include_alternatives:
            return [request.profile]
        return [request.profile] + [value for value in settings.allowed_profiles if value != request.profile]

    def _objective_lambdas(self, objective: str) -> list[float]:
        if objective == "fastest":
            return [0.0]
        if objective == "minimum_exposure":
            return [max(settings.min_exposure_penalties), median(settings.min_exposure_penalties), min(settings.min_exposure_penalties)]
        return [median(settings.balanced_penalties), max(settings.balanced_penalties), min(settings.balanced_penalties)]

    def _score_candidate(self, objective: str, duration_s: float, exposure_score: float) -> tuple[float, float]:
        if objective == "fastest":
            return (duration_s, exposure_score)
        if objective == "minimum_exposure":
            return (exposure_score, duration_s)
        return (duration_s + exposure_score * 7.0, exposure_score)

    def _candidate_warning(self, objective: str, overlap_ratio: float, fastest_duration: float, duration_s: float, fastest_exposure: float, exposure_score: float) -> list[str]:
        warnings: list[str] = []
        if overlap_ratio >= settings.route_overlap_threshold:
            warnings.append("Route strongly overlaps another result.")
        if objective != "fastest" and duration_s > fastest_duration and exposure_score >= fastest_exposure:
            warnings.append("This option is slower without reducing exposure.")
        return warnings

    def _solve_candidate(
        self,
        *,
        objective: str,
        graph: nx.MultiDiGraph,
        projected_graph: nx.MultiDiGraph,
        projected_sites: list[tuple[SurveillanceSite, Point]],
        avoid_kinds: set[str],
        request: RouteRequest,
        origin_node: int,
        destination_node: int,
        fastest_duration: float,
        fastest_exposure: float,
        existing_edge_sets: list[set[tuple[int, int, int]]],
    ) -> RouteMetrics | None:
        prior_edges = set().union(*existing_edge_sets) if existing_edge_sets else set()
        best: tuple[tuple[float, float], RouteMetrics] | None = None

        overlap_penalties = [0.0] if not existing_edge_sets else [0.0, settings.route_diversity_penalty, settings.route_diversity_penalty * 1.5]
        for lambda_penalty in self._objective_lambdas(objective):
            for overlap_penalty in overlap_penalties:
                penalties = self._compute_edge_penalties(
                    projected_graph,
                    projected_sites,
                    avoid_kinds,
                    request.corridor_m,
                    request.exposure_radius_m,
                    lambda_penalty,
                    prior_edges,
                    overlap_penalty,
                )
                self._apply_weights(graph, projected_graph, penalties)
                nodes = ox.routing.shortest_path(graph, origin_node, destination_node, weight="navigator_weight")
                if nodes is None:
                    continue

                duration_s, distance_m, exposure_score, encountered = self._route_duration_distance_exposure(
                    graph,
                    projected_graph,
                    nodes,
                    projected_sites,
                    request.corridor_m,
                    request.exposure_radius_m,
                    avoid_kinds,
                )
                if objective != "fastest" and duration_s > fastest_duration * (1.0 + request.max_detour_ratio):
                    continue

                edge_set = self._edge_set_for_nodes(graph, nodes)
                overlap_ratio = self._max_overlap_ratio(edge_set, existing_edge_sets)
                if existing_edge_sets and overlap_ratio >= settings.route_overlap_threshold and overlap_penalty == 0.0:
                    continue

                coords = self._route_coords(graph, nodes)
                metrics = RouteMetrics(
                    nodes=nodes,
                    coords_latlng=coords,
                    duration_s=duration_s,
                    distance_m=distance_m,
                    exposure_score=exposure_score,
                    encountered_sites=encountered,
                    warnings=self._candidate_warning(objective, overlap_ratio, fastest_duration, duration_s, fastest_exposure, exposure_score),
                    overlap_ratio=overlap_ratio,
                )
                score = self._score_candidate(objective, duration_s, exposure_score)
                if best is None or score < best[0]:
                    best = (score, metrics)

        return best[1] if best is not None else None

    def compute_routes(self, db: Session, request: RouteRequest) -> RouteResponse:
        left, bottom, right, top = self._expanded_bbox(request)
        graph, used_cached_graph = graph_cache.load_or_create(left, bottom, right, top, network_type="drive")
        projected_graph = ox.project_graph(graph)

        site_left, site_bottom, site_right, site_top = self._site_query_bounds(
            left,
            bottom,
            right,
            top,
            max(request.exposure_radius_m, request.corridor_m),
        )
        sites, _ = surveillance_service.list_sites(
            db,
            south=site_bottom,
            west=site_left,
            north=site_top,
            east=site_right,
            kinds=request.avoid_kinds or None,
            verified_only=request.verified_only,
            limit=5000,
        )
        avoid_kinds = set(request.avoid_kinds or [site.kind for site in sites])
        if not avoid_kinds:
            avoid_kinds = set(settings.allowed_kinds)
        projected_sites = self._project_site_points(sites, projected_graph.graph["crs"])

        origin_node = ox.distance.nearest_nodes(graph, request.origin.longitude, request.origin.latitude)
        destination_node = ox.distance.nearest_nodes(graph, request.destination.longitude, request.destination.latitude)

        fastest_penalties = self._compute_edge_penalties(
            projected_graph,
            projected_sites,
            avoid_kinds,
            request.corridor_m,
            request.exposure_radius_m,
            0.0,
        )
        self._apply_weights(graph, projected_graph, fastest_penalties)
        fastest_nodes = ox.routing.shortest_path(graph, origin_node, destination_node, weight="navigator_weight")
        if fastest_nodes is None:
            raise ValueError("no drivable route found between origin and destination")

        fastest_duration, fastest_distance, fastest_exposure, fastest_encountered = self._route_duration_distance_exposure(
            graph,
            projected_graph,
            fastest_nodes,
            projected_sites,
            request.corridor_m,
            request.exposure_radius_m,
            avoid_kinds,
        )
        routes_by_label: dict[str, RouteMetrics] = {
            "fastest": RouteMetrics(
                nodes=fastest_nodes,
                coords_latlng=self._route_coords(graph, fastest_nodes),
                duration_s=fastest_duration,
                distance_m=fastest_distance,
                exposure_score=fastest_exposure,
                encountered_sites=fastest_encountered,
                warnings=[],
            )
        }

        existing_edge_sets = [self._edge_set_for_nodes(graph, fastest_nodes)]
        for objective in self._objective_order(request):
            if objective == "fastest":
                continue
            metrics = self._solve_candidate(
                objective=objective,
                graph=graph,
                projected_graph=projected_graph,
                projected_sites=projected_sites,
                avoid_kinds=avoid_kinds,
                request=request,
                origin_node=origin_node,
                destination_node=destination_node,
                fastest_duration=fastest_duration,
                fastest_exposure=fastest_exposure,
                existing_edge_sets=existing_edge_sets,
            )
            if metrics is None:
                continue
            if tuple(metrics.nodes) == tuple(fastest_nodes):
                continue
            existing_edge_sets.append(self._edge_set_for_nodes(graph, metrics.nodes))
            routes_by_label[objective] = metrics

        if request.profile not in routes_by_label:
            raise ValueError("no route candidates available for requested profile")

        ordered_labels = self._objective_order(request)
        ordered_metrics = [(label, routes_by_label[label]) for label in ordered_labels if label in routes_by_label]

        encountered_sites_map: dict[int, SurveillanceSite] = {}
        route_summaries: list[RouteSummary] = []
        for index, (label, metrics) in enumerate(ordered_metrics, start=1):
            for site in metrics.encountered_sites:
                encountered_sites_map[site.id] = site
            left_b, bottom_b, right_b, top_b = linestring_bounds(metrics.coords_latlng)
            route_summaries.append(
                RouteSummary(
                    route_id=f"route-{index}",
                    label="Fastest" if label == "fastest" else "Balanced" if label == "balanced" else "Minimum exposure",
                    profile=label,
                    distance_m=round(metrics.distance_m, 1),
                    duration_s=round(metrics.duration_s, 1),
                    exposure_score=round(metrics.exposure_score, 2),
                    encountered_count=len(metrics.encountered_sites),
                    geometry={
                        "type": "Feature",
                        "geometry": {
                            "type": "LineString",
                            "coordinates": [[lng, lat] for lat, lng in metrics.coords_latlng],
                        },
                        "properties": {
                            "overlap_ratio": round(metrics.overlap_ratio, 3),
                        },
                    },
                    bounds=Bounds(south=bottom_b, west=left_b, north=top_b, east=right_b),
                    warnings=metrics.warnings,
                )
            )

        return RouteResponse(
            routes=route_summaries,
            encountered_sites=[SiteRead.model_validate(site) for site in encountered_sites_map.values()],
            used_cached_graph=used_cached_graph,
            graph_bounds=self._serialize_bounds(left, bottom, right, top),
        )


routing_service = RoutingService()
