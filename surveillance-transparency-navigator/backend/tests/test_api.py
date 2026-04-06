from __future__ import annotations

import networkx as nx
import pytest
from shapely.geometry import LineString

from app.services.routing import routing_service


def _make_graph():
    graph = nx.MultiDiGraph()
    graph.graph["crs"] = "EPSG:4326"

    graph.add_node(1, x=0.0, y=0.0)
    graph.add_node(2, x=1.0, y=0.0)
    graph.add_node(3, x=2.0, y=0.0)
    graph.add_node(4, x=1.0, y=1.0)

    graph.add_edge(1, 2, 0, length=100.0, travel_time=10.0, geometry=LineString([(0.0, 0.0), (1.0, 0.0)]))
    graph.add_edge(2, 3, 0, length=100.0, travel_time=10.0, geometry=LineString([(1.0, 0.0), (2.0, 0.0)]))
    graph.add_edge(1, 4, 0, length=160.0, travel_time=13.0, geometry=LineString([(0.0, 0.0), (1.0, 1.0)]))
    graph.add_edge(4, 3, 0, length=160.0, travel_time=13.0, geometry=LineString([(1.0, 1.0), (2.0, 0.0)]))
    return graph


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"


def test_public_report_is_pending(client):
    create = client.post(
        "/api/sites",
        json={
            "label": "Test ALPR",
            "kind": "alpr",
            "latitude": 33.45,
            "longitude": -112.07,
            "severity": 4,
            "confidence": 5,
        },
    )
    assert create.status_code == 201
    payload = create.json()
    assert payload["verified"] is False
    assert payload["verification_status"] == "pending"

    listed = client.get("/api/sites")
    assert listed.status_code == 200
    assert listed.json()["total"] == 1


def test_admin_delete_is_hard_delete(client, admin_headers):
    create = client.post(
        "/api/sites",
        json={
            "label": "Delete me",
            "kind": "alpr",
            "latitude": 33.45,
            "longitude": -112.07,
        },
    )
    site_id = create.json()["id"]

    deleted = client.delete(f"/api/sites/{site_id}", headers=admin_headers)
    assert deleted.status_code == 204

    listed = client.get("/api/sites")
    assert listed.status_code == 200
    assert listed.json()["total"] == 0


def test_import_csv_requires_admin_key(client):
    response = client.post(
        "/api/sites/import",
        data={
            "format": "csv",
            "raw_text": "label,kind,latitude,longitude\nCamera 1,traffic_camera,33.1,-112.1\n",
        },
    )
    assert response.status_code == 401


def test_import_csv_with_admin_key(client, admin_headers):
    response = client.post(
        "/api/sites/import",
        headers=admin_headers,
        data={
            "format": "csv",
            "raw_text": "label,kind,latitude,longitude,verification_status\nCamera 1,traffic_camera,33.1,-112.1,verified\n",
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["inserted"] == 1
    assert payload["updated"] == 0

    listed = client.get("/api/sites?verified_only=true")
    assert listed.status_code == 200
    assert listed.json()["total"] == 1


@pytest.mark.parametrize(
    "payload,expected_status",
    [
        (
            {
                "label": "Bad kind",
                "kind": "unknown",
                "latitude": 33.45,
                "longitude": -112.07,
            },
            422,
        ),
        (
            {
                "label": "Bad lat",
                "kind": "alpr",
                "latitude": 140,
                "longitude": -112.07,
            },
            422,
        ),
    ],
)
def test_create_site_validation(client, payload, expected_status):
    response = client.post("/api/sites", json=payload)
    assert response.status_code == expected_status
