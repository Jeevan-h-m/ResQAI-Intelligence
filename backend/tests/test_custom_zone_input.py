"""Custom zone input: validation, estimated-road fallback, normalisation, summary."""
from __future__ import annotations

import copy

from fastapi.testclient import TestClient

import backend.app.integrations.routing_client as routing_client
import gis.resqai_planner as planner
from backend.app.api.gis_routes import SAMPLE_GENERIC_INPUT
from backend.app.main import app

client = TestClient(app)


def _offline(monkeypatch):
    def boom(**_kw):
        raise RuntimeError("OpenStreetMap road network unavailable (test)")
    monkeypatch.setattr(planner, "load_osm_road_network", boom)
    monkeypatch.setattr(routing_client, "load_osm_closures", lambda: {"blocked_segment_ids": []})


def test_sample_endpoint_validates_clean():
    sample = client.get("/api/v1/gis/plan-generic/sample").json()
    report = client.post("/api/v1/gis/plan-generic/validate", json=sample).json()
    assert report["valid"] and not report["errors"]
    assert report["stats"]["zones"] == 2


def test_validation_reports_all_problems_at_once():
    bad = copy.deepcopy(SAMPLE_GENERIC_INPUT)
    bad["affected_zones"].append(dict(bad["affected_zones"][0]))           # duplicate zone
    bad["resources"] = [{"resource_id": "X", "resource_type": "water", "quantity": 5, "facility_id": "NOPE"}]
    report = client.post("/api/v1/gis/plan-generic/validate", json=bad).json()
    codes = {e["code"] for e in report["errors"]}
    assert {"duplicate_id", "unknown_facility"} <= codes
    r = client.post("/api/v1/gis/plan-generic", json=bad)
    assert r.status_code == 422 and len(r.json()["detail"]["errors"]) >= 2


def test_warns_on_shortfall_and_unsupplied_type():
    data = copy.deepcopy(SAMPLE_GENERIC_INPUT)
    data["affected_zones"][0]["resource_requirements"].append({"resource_type": "boats", "required_quantity": 3})
    warns = {w["code"] for w in client.post("/api/v1/gis/plan-generic/validate", json=data).json()["warnings"]}
    assert "no_supply" in warns and "shortfall" in warns   # water demand 100 vs supply 110? medical 20 vs 15


def test_offline_falls_back_to_estimated_and_summarises(monkeypatch):
    _offline(monkeypatch)
    r = client.post("/api/v1/gis/plan-generic", json=SAMPLE_GENERIC_INPUT)
    assert r.status_code == 200, r.text
    plan = r.json()
    assert plan["routing_source"] == "estimated_straight_line"
    assert plan["routing_fallback"]["used"] is True
    s = plan["summary"]
    assert s["total_required"] == 120 and s["total_delivered"] == 115   # medical kits short by 5
    assert {z["zone_id"] for z in s["zones"]} == {"ZONE_A", "ZONE_B"}
    assert plan["allocation"]["allocations"][0]["travel_cost"] > 0
    assert plan["routes_checked"]  # route geometry present for the map


def test_strict_osm_mode_still_errors_when_offline(monkeypatch):
    _offline(monkeypatch)
    data = {**SAMPLE_GENERIC_INPUT, "routing_mode": "osm"}
    assert client.post("/api/v1/gis/plan-generic", json=data).status_code == 500


def test_estimated_mode_never_contacts_osm(monkeypatch):
    def fail(**_kw):
        raise AssertionError("OSM must not be called")
    monkeypatch.setattr(planner, "load_osm_road_network", fail)
    monkeypatch.setattr(routing_client, "load_osm_closures", lambda: {"blocked_segment_ids": []})
    data = {**SAMPLE_GENERIC_INPUT, "routing_mode": "estimated"}
    assert client.post("/api/v1/gis/plan-generic", json=data).json()["routing_source"] == "estimated_straight_line"


def test_case_and_status_variants_are_normalised(monkeypatch):
    _offline(monkeypatch)
    data = copy.deepcopy(SAMPLE_GENERIC_INPUT)
    data["affected_zones"][0]["resource_requirements"][0]["resource_type"] = "  Water "
    data["facilities"][0]["operational_status"] = "Active"
    data["facilities"][0]["available_resources"][0]["resource_type"] = "WATER"
    plan = client.post("/api/v1/gis/plan-generic", json=data).json()
    assert plan["summary"]["zones"][0]["delivered_total"] > 0
    assert any(a["from_location_id"] == "DEPOT_1" for a in plan["allocation"]["allocations"])


def test_priority_zone_served_first_when_scarce(monkeypatch):
    _offline(monkeypatch)
    data = copy.deepcopy(SAMPLE_GENERIC_INPUT)
    data["facilities"] = [data["facilities"][0]]            # only 80 water, demand 100
    plan = client.post("/api/v1/gis/plan-generic", json=data).json()
    by_zone = {z["zone_id"]: z for z in plan["summary"]["zones"]}
    assert by_zone["ZONE_A"]["delivered"].get("water") == 60   # priority 3 fully served
    assert by_zone["ZONE_B"]["delivered"].get("water") == 20
