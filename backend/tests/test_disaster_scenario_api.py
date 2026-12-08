from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.api import disaster_routes

client = TestClient(app)


def _scenario(requirements=True):
    return {
        "scenario_id": "SCENARIO_X",
        "locations": [{"location_id": "ZONE_X", "latitude": 1.0, "longitude": 1.0}],
        "resources": [],
        "resource_requirements": [{"requirement_id": "R"}] if requirements else [],
    }


def test_scenario_endpoint_passes_drill_arguments(monkeypatch):
    seen = {}
    monkeypatch.setattr(
        disaster_routes, "build_latest_disaster_scenario",
        lambda **kwargs: seen.update(kwargs) or _scenario(),
    )
    response = client.get("/api/v1/disaster/scenario?lat=12.97&lon=77.59&magnitude=6.2")
    assert response.status_code == 200
    assert seen["drill"] == {"latitude": 12.97, "longitude": 77.59, "magnitude": 6.2}


def test_scenario_endpoint_rejects_partial_drill(monkeypatch):
    monkeypatch.setattr(disaster_routes, "build_latest_disaster_scenario", lambda **kw: _scenario())
    assert client.get("/api/v1/disaster/scenario?lat=12.97&lon=77.59").status_code == 422


def test_scenario_plan_endpoint_returns_scenario_and_plan(monkeypatch):
    monkeypatch.setattr(disaster_routes, "build_latest_disaster_scenario", lambda **kw: _scenario())
    monkeypatch.setattr(disaster_routes, "create_osm_plan", lambda scenario: {"routes_checked": {}})
    response = client.post("/api/v1/disaster/scenario/osm-plan")
    assert response.status_code == 200
    assert response.json()["response_plan"] == {"routes_checked": {}}
    assert response.json()["scenario"]["scenario_id"] == "SCENARIO_X"


def test_scenario_plan_endpoint_skips_routing_without_demand(monkeypatch):
    monkeypatch.setattr(disaster_routes, "build_latest_disaster_scenario",
                        lambda **kw: _scenario(requirements=False))

    def must_not_run(scenario):
        raise AssertionError("routing must not run when there is no demand")

    monkeypatch.setattr(disaster_routes, "create_osm_plan", must_not_run)
    response = client.post("/api/v1/disaster/scenario/osm-plan")
    assert response.status_code == 200
    assert response.json()["response_plan"] is None


def test_scenario_plan_endpoint_maps_value_errors_to_422(monkeypatch):
    def bad(**kwargs):
        raise ValueError("No USGS event in the current feed lies within 50 km")

    monkeypatch.setattr(disaster_routes, "build_latest_disaster_scenario", bad)
    assert client.post("/api/v1/disaster/scenario/osm-plan").status_code == 422
