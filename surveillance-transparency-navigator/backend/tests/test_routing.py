from __future__ import annotations

import networkx as nx
from shapely.geometry import LineString, Point

from app.database import SessionLocal
from app.models import SurveillanceSite
from app.schemas import Coordinate, RouteRequest
from app.services.graph_cache import graph_cache
from app.services.routing import RoutingService


def _stub_graph():
    graph = nx.MultiDiGraph()
    graph.graph["crs"] = "EPSG:4326"
    graph.add_node(1, x=0.0, y=0.0)
    graph.add_node(2, x=70.0, y=0.0)
    graph.add_node(3, x=140.0, y=0.0)
    graph.add_node(4, x=70.0, y=80.0)

    graph.add_edge(1, 2, 0, length=100.0, travel_time=10.0, geometry=LineString([(0.0, 0.0), (70.0, 0.0)]))
    graph.add_edge(2, 3, 0, length=100.0, travel_time=10.0, geometry=LineString([(70.0, 0.0), (140.0, 0.0)]))
    graph.add_edge(1, 4, 0, length=140.0, travel_time=12.0, geometry=LineString([(0.0, 0.0), (70.0, 80.0)]))
    graph.add_edge(4, 3, 0, length=140.0, travel_time=12.0, geometry=LineString([(70.0, 80.0), (140.0, 0.0)]))
    return graph


def test_route_coords_are_merged():
    service = RoutingService()
    graph = _stub_graph()
    coords = service._route_coords(graph, [1, 2, 3])
    assert coords == [(0.0, 0.0), (0.0, 70.0), (0.0, 140.0)]


def test_verified_only_routing_filters_pending_sites(monkeypatch):
    service = RoutingService()
    graph = _stub_graph()
    monkeypatch.setattr(graph_cache, "load_or_create", lambda *args, **kwargs: (graph, True))
    monkeypatch.setattr("osmnx.project_graph", lambda g: g)
    monkeypatch.setattr("osmnx.distance.nearest_nodes", lambda g, x, y: 1 if x <= 0 else 3)
    monkeypatch.setattr(service, "_project_site_points", lambda sites, target_crs: [(site, Point(site.longitude, site.latitude)) for site in sites])

    db = SessionLocal()
    db.query(SurveillanceSite).delete()
    db.add(
        SurveillanceSite(
            label="Pending near route",
            kind="alpr",
            latitude=0.0,
            longitude=70.0,
            severity=5,
            confidence=5,
            verified=False,
            verification_status="pending",
        )
    )
    db.add(
        SurveillanceSite(
            label="Verified near route",
            kind="alpr",
            latitude=80.0,
            longitude=70.0,
            severity=2,
            confidence=2,
            verified=True,
            verification_status="verified",
        )
    )
    db.commit()

    payload = RouteRequest(
        origin=Coordinate(latitude=0.0, longitude=0.0),
        destination=Coordinate(latitude=0.0, longitude=140.0),
        profile="balanced",
        avoid_kinds=["alpr"],
        verified_only=True,
    )
    response = service.compute_routes(db, payload)
    labels = {site.label for site in response.encountered_sites}
    assert "Pending near route" not in labels
    assert "Verified near route" in labels
    db.close()


def test_corridor_and_direction_affect_route_choice(monkeypatch):
    service = RoutingService()
    graph = _stub_graph()
    monkeypatch.setattr(graph_cache, "load_or_create", lambda *args, **kwargs: (graph, True))
    monkeypatch.setattr("osmnx.project_graph", lambda g: g)
    monkeypatch.setattr("osmnx.distance.nearest_nodes", lambda g, x, y: 1 if x <= 0 else 3)
    monkeypatch.setattr(service, "_project_site_points", lambda sites, target_crs: [(site, Point(site.longitude, site.latitude)) for site in sites])

    db = SessionLocal()
    db.query(SurveillanceSite).delete()
    db.add(
        SurveillanceSite(
            label="Directional camera",
            kind="traffic_camera",
            latitude=0.0,
            longitude=70.0,
            severity=5,
            confidence=5,
            direction_deg=90.0,
            radius_m=30.0,
            verified=True,
            verification_status="verified",
        )
    )
    db.commit()

    narrow = service.compute_routes(
        db,
        RouteRequest(
            origin=Coordinate(latitude=0.0, longitude=0.0),
            destination=Coordinate(latitude=0.0, longitude=140.0),
            profile="minimum_exposure",
            avoid_kinds=["traffic_camera"],
            corridor_m=20.0,
            exposure_radius_m=20.0,
            include_alternatives=False,
            verified_only=True,
        ),
    )
    wide = service.compute_routes(
        db,
        RouteRequest(
            origin=Coordinate(latitude=0.0, longitude=0.0),
            destination=Coordinate(latitude=0.0, longitude=140.0),
            profile="minimum_exposure",
            avoid_kinds=["traffic_camera"],
            corridor_m=120.0,
            exposure_radius_m=120.0,
            include_alternatives=False,
            verified_only=True,
        ),
    )

    assert narrow.routes[0].geometry["geometry"]["coordinates"] != wide.routes[0].geometry["geometry"]["coordinates"]
    db.close()
