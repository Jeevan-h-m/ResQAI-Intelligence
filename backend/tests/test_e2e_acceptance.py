"""End-to-end 16-step offline acceptance test for ResQAI."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.app.config import clear_settings_cache
from backend.app.main import app
from backend.app.services import runtime_store
from digital_twin import osm_closures, updater


@pytest.fixture(autouse=True)
def isolated_e2e_env(tmp_path, monkeypatch):
    monkeypatch.setattr(runtime_store, "RUNTIME_DIR", tmp_path)
    monkeypatch.setattr(osm_closures, "CLOSURES_FILE", tmp_path / "osm_road_closures.json")
    monkeypatch.setenv("RESQAI_APP_MODE", "offline_demo")
    monkeypatch.setenv("RESQAI_AGENT_MODE", "deterministic")
    monkeypatch.setenv("RESQAI_AUTH_MODE", "demo")
    clear_settings_cache()
    updater._current_state = None
    yield
    updater._current_state = None
    clear_settings_cache()


def test_complete_16_step_offline_acceptance_workflow():
    client = TestClient(app)

    # 1. Load simulated disaster event
    eq_resp = client.get("/api/v1/earthquakes")
    assert eq_resp.status_code == 200
    earthquakes = eq_resp.json()["earthquakes"]
    assert len(earthquakes) >= 1
    primary_event = earthquakes[0]
    event_id = primary_event["source_event_id"]

    # 2 & 3. Generate integrated disaster assessment & identify affected zones
    ass_resp = client.get(
        f"/api/v1/disaster/assessments/integrated?event_id={event_id}"
        f"&lat={primary_event['latitude']}&lon={primary_event['longitude']}&magnitude={primary_event['magnitude']}"
    )
    assert ass_resp.status_code == 200
    assessment = ass_resp.json()
    assert assessment["event_id"] == event_id
    assert assessment["impact_radius_km"] > 0
    assert len(assessment["affected_zones"]) >= 1

    # 4. Load configured simulated resources from Digital Twin
    res_resp = client.get("/api/v1/digital-twin/resources")
    assert res_resp.status_code == 200
    assert res_resp.json()["count"] >= 1

    # 5, 6, 7, 8. Calculate GIS routes & OR-Tools allocation and retrieve via API
    plan_resp = client.get("/api/v1/gis/plan")
    assert plan_resp.status_code == 200
    baseline_plan = plan_resp.json()
    assert "routes_checked" in baseline_plan
    assert len(baseline_plan["allocation"]["allocations"]) >= 1

    # 9, 10, 11. Block a road segment, recalculate routes, verify alternative/unreachable
    # Blocking ROAD003 forces LOC001 -> LOC002 to take ROAD001 -> ROAD002 (alternative route)
    block_resp = client.post("/api/v1/digital-twin/roads/simulated/block", json={"road_id": "ROAD003"})
    assert block_resp.status_code == 200
    assert block_resp.json()["status"] == "blocked"

    recalc_resp = client.post("/api/v1/gis/recalculate", json={"mode": "simulated"})
    assert recalc_resp.status_code == 200
    recalc_data = recalc_resp.json()
    alt_route = recalc_data["plan"]["routes_checked"]["LOC001->LOC002"]
    assert alt_route["found"] is True
    assert alt_route["path"] == ["NODE001", "NODE002", "NODE003"]

    # Blocking ROAD002 as well makes LOC002 unreachable from LOC001
    assert client.post("/api/v1/digital-twin/roads/simulated/block", json={"road_id": "ROAD002"}).status_code == 200
    unreach_resp = client.post("/api/v1/gis/recalculate", json={"mode": "simulated"})
    assert unreach_resp.status_code == 200
    assert unreach_resp.json()["plan"]["routes_checked"]["LOC001->LOC002"]["found"] is False

    # Reopen ROAD002 and ROAD003 before agent run
    assert client.post("/api/v1/digital-twin/roads/simulated/unblock", json={"road_id": "ROAD002"}).status_code == 200
    assert client.post("/api/v1/digital-twin/roads/simulated/unblock", json={"road_id": "ROAD003"}).status_code == 200

    # 12, 13, 14. Run agentic workflow, verify tool execution & recommendation
    agent_resp = client.post("/api/v1/agent/run", json={"event_id": event_id, "simulate_road_id": "ROAD003"})
    assert agent_resp.status_code == 200
    agent_run = agent_resp.json()
    assert agent_run["status"] == "completed"
    assert len(agent_run["tool_calls"]) >= 9
    assert all(tr["ok"] for tr in agent_run["tool_results"])
    assert agent_run["recommendation"]["requires_human_approval"] is True
    assert agent_run["approval"]["status"] == "proposed"

    # 15 & 16. Approve recommendation and verify persisted audit record & gating
    approval_id = agent_run["approval"]["approval_id"]
    approve_resp = client.post(
        f"/api/v1/approvals/{approval_id}/approve",
        json={"operator_id": "commander-e2e", "comments": "Verified routes and allocation"},
    )
    assert approve_resp.status_code == 200
    approved = approve_resp.json()
    assert approved["status"] == "approved"
    assert approved["operator_id"] == "commander-e2e"
    assert approved["decided_at"] is not None

    # Approval gating: cannot re-transition an already approved record
    conflict_resp = client.post(f"/api/v1/approvals/{approval_id}/reject", json={})
    assert conflict_resp.status_code == 409

    # Audit record persists in history
    history_resp = client.get("/api/v1/approvals")
    assert history_resp.status_code == 200
    assert any(row["approval_id"] == approval_id and row["status"] == "approved" for row in history_resp.json()["approvals"])
