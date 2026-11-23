from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.api import gis_routes, digital_twin_routes

client = TestClient(app)

OSM_SEGMENT_ID = "osm:362206700:11854384388:263155937"

REALISTIC_OSM_PAYLOAD = {
    "radius_m": 1500,
    "fallback_speed_kmh": 30.0,
    "locations": [
        {
            "location_id": "LOC001",
            "name": "Ambulance Station A",
            "location_type": "resource_station",
            "latitude": 12.9716,
            "longitude": 77.5946,
            "status": "operational",
        },
        {
            "location_id": "LOC002",
            "name": "Disaster Zone A",
            "location_type": "disaster_zone",
            "latitude": 12.98,
            "longitude": 77.595,
            "status": "operational",
        },
        {
            "location_id": "LOC003",
            "name": "Disaster Zone B",
            "location_type": "disaster_zone",
            "latitude": 12.985,
            "longitude": 77.605,
            "status": "operational",
        },
        {
            "location_id": "LOC004",
            "name": "Hospital A",
            "location_type": "hospital",
            "latitude": 12.975,
            "longitude": 77.6,
            "status": "operational",
        },
    ],
    "resources": [
        {
            "resource_id": "RES001",
            "resource_type": "ambulance",
            "location_id": "LOC001",
            "available_quantity": 3,
            "status": "available",
            "unit": "vehicle",
        },
        {
            "resource_id": "RES002",
            "resource_type": "rescue_team",
            "location_id": "LOC001",
            "available_quantity": 2,
            "status": "available",
            "unit": "team",
        },
    ],
    "resource_requirements": [
        {
            "requirement_id": "REQ001",
            "zone_id": "LOC002",
            "resource_type": "ambulance",
            "required_quantity": 2,
            "priority": 5,
        },
        {
            "requirement_id": "REQ002",
            "zone_id": "LOC003",
            "resource_type": "ambulance",
            "required_quantity": 2,
            "priority": 4,
        },
    ],
}


# Digital Twin API tests

def test_get_digital_twin_state_success(monkeypatch):
    fake_state = {
        "metadata": {"twin_id": "RESQAI-TWIN-001"},
        "disaster_events": [],
        "warnings": ["Database unavailable"],
        "road_network": {"nodes": [], "roads": []},
        "osm_road_closures": [],
        "locations": [],
        "resources": [],
        "resource_requirements": [],
    }

    monkeypatch.setattr(
        digital_twin_routes,
        "build_twin_state",
        lambda: fake_state,
    )

    monkeypatch.setattr(
        digital_twin_routes,
        "validate_twin_state",
        lambda state: ([], []),
    )

    response = client.get("/api/v1/digital-twin/state")

    assert response.status_code == 200, response.text
    assert response.json()["metadata"]["twin_id"] == "RESQAI-TWIN-001"
    assert response.json()["disaster_events"] == []


def test_block_osm_road_success(monkeypatch):
    monkeypatch.setattr(
        digital_twin_routes,
        "set_osm_segment_blocked",
        lambda segment_id, blocked: {
            "blocked_osm_segments": [segment_id],
        },
    )

    response = client.post(
        "/api/v1/digital-twin/roads/block",
        json={"segment_id": OSM_SEGMENT_ID},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "blocked"
    assert response.json()["segment_id"] == OSM_SEGMENT_ID


def test_unblock_osm_road_success(monkeypatch):
    monkeypatch.setattr(
        digital_twin_routes,
        "set_osm_segment_blocked",
        lambda segment_id, blocked: {
            "blocked_osm_segments": [],
        },
    )

    response = client.post(
        "/api/v1/digital-twin/roads/unblock",
        json={"segment_id": OSM_SEGMENT_ID},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "open"
    assert response.json()["segment_id"] == OSM_SEGMENT_ID


def test_block_invalid_osm_road(monkeypatch):
    def invalid_segment(segment_id, blocked):
        raise ValueError("Invalid OSM segment ID")

    monkeypatch.setattr(
        digital_twin_routes,
        "set_osm_segment_blocked",
        invalid_segment,
    )

    response = client.post(
        "/api/v1/digital-twin/roads/block",
        json={"segment_id": "INVALID"},
    )

    assert response.status_code == 422


# GIS OSM planning API tests

def test_osm_plan_success(monkeypatch):
    fake_plan = {
        "routing_source": "OpenStreetMap",
        "routing_metric": "travel_time_min",
        "travel_cost_unit": "seconds",
        "blocked_osm_segments": [],
        "skipped_osm_segments": [],
        "routes_checked": {},
        "allocation": {},
    }

    monkeypatch.setattr(
        gis_routes,
        "create_osm_plan",
        lambda payload: fake_plan,
    )

    response = client.post(
        "/api/v1/gis/osm-plan",
        json=REALISTIC_OSM_PAYLOAD,
    )

    assert response.status_code == 200
    assert response.json()["routing_source"] == "OpenStreetMap"
    assert response.json()["skipped_osm_segments"] == []


def test_osm_plan_invalid_payload(monkeypatch):
    def invalid_payload(payload):
        raise ValueError("Invalid OSM planning input")

    monkeypatch.setattr(
        gis_routes,
        "create_osm_plan",
        invalid_payload,
    )

    response = client.post(
        "/api/v1/gis/osm-plan",
        json={},
    )

    assert response.status_code == 422


def test_osm_plan_internal_error(monkeypatch):
    def internal_error(payload):
        raise RuntimeError("Simulated OSM service failure")

    monkeypatch.setattr(
        gis_routes,
        "create_osm_plan",
        internal_error,
    )

    response = client.post(
        "/api/v1/gis/osm-plan",
        json=REALISTIC_OSM_PAYLOAD,
    )

    assert response.status_code == 500