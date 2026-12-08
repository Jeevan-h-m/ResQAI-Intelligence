
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.api import earthquake_routes, disaster_routes, gis_routes

client = TestClient(app)


def test_health_endpoint():
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "project": "ResQAI",
        "module": "earthquake",
        "modules": ["earthquake", "landslide"],
    }


def test_earthquake_endpoint(monkeypatch):
    monkeypatch.setattr(
        earthquake_routes,
        "get_earthquakes_from_database",
        lambda: [],
    )

    response = client.get("/api/v1/earthquakes")

    assert response.status_code == 200
    assert response.json() == {
        "count": 0,
        "earthquakes": [],
    }


def test_disaster_assessments_endpoint(monkeypatch):
    monkeypatch.setattr(
        disaster_routes,
        "get_earthquakes",
        lambda: [],
    )

    response = client.get("/api/v1/disaster/assessments")

    assert response.status_code == 200
    assert response.json() == {
        "count": 0,
        "assessments": [],
    }


def test_earthquake_endpoint_handles_service_error(monkeypatch):
    def simulate_service_error():
        raise RuntimeError("Simulated service failure")

    monkeypatch.setattr(
        earthquake_routes,
        "get_earthquakes_from_database",
        simulate_service_error,
    )
    test_client = TestClient(app, raise_server_exceptions=False)
    response = test_client.get("/api/v1/earthquakes")
    assert response.status_code == 500

def test_sync_earthquakes_endpoint(monkeypatch):
    def fake_sync():
        return {
            "fetched_count": 3,
            "database_affected_rows": 3,
        }

    monkeypatch.setattr(
        earthquake_routes,
        "sync_earthquakes_to_database",
        fake_sync,
    )

    response = client.post("/api/v1/earthquakes/sync")

    assert response.status_code == 200
    assert response.json() == {
        "fetched_count": 3,
        "database_affected_rows": 3,
    }

def test_gis_response_plan_endpoint(monkeypatch):
    sample_plan = {
        "status": "success",
        "routes": [],
        "allocations": [],
    }

    monkeypatch.setattr(
        gis_routes,
        "create_simulated_plan",
        lambda: sample_plan,
    )

    response = client.get("/api/v1/gis/plan")

    assert response.status_code == 200
    assert response.json() == sample_plan