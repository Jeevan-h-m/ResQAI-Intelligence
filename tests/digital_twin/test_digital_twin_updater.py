"""Tests for Digital Twin state initialization, updates, refresh, and persistence."""
from __future__ import annotations

import pytest

from backend.app.config import clear_settings_cache
from backend.app.services import runtime_store
from digital_twin import osm_closures, updater
from digital_twin.validator import validate_twin_state


@pytest.fixture(autouse=True)
def isolated_twin_runtime(tmp_path, monkeypatch):
    monkeypatch.setattr(runtime_store, "RUNTIME_DIR", tmp_path)
    monkeypatch.setattr(osm_closures, "CLOSURES_FILE", tmp_path / "osm_road_closures.json")
    monkeypatch.setenv("RESQAI_APP_MODE", "offline_demo")
    clear_settings_cache()
    updater._current_state = None
    yield
    updater._current_state = None
    clear_settings_cache()


def test_initial_state_validation_passes():
    state = updater.initialize_state()
    errors, _ = validate_twin_state(state)
    assert errors == []
    assert "section_timestamps" in state["metadata"]


def test_resource_update_persists_across_reinit():
    updater.initialize_state()
    updated = updater.update_resource("RES001", 0)
    assert updated["available_quantity"] == 0
    assert updated["status"] == "unavailable"

    updater._current_state = None
    reloaded = updater.initialize_state()
    res001 = next(r for r in reloaded["resources"] if r["resource_id"] == "RES001")
    assert res001["available_quantity"] == 0
    assert res001["status"] == "unavailable"


def test_location_and_road_closure_updates_and_refresh():
    updater.initialize_state()
    loc = updater.update_location_status("LOC002", "damaged")
    assert loc["status"] == "damaged"

    road = updater.update_road_status("ROAD001", "blocked")
    assert road["status"] == "blocked"

    closure = updater.update_osm_closure("osm:111:222:333", True)
    assert "osm:111:222:333" in closure["blocked_segment_ids"]

    refreshed = updater.refresh_state()
    assert next(r for r in refreshed["road_network"]["roads"] if r["road_id"] == "ROAD001")["status"] == "blocked"
    assert next(l for l in refreshed["locations"] if l["location_id"] == "LOC002")["status"] == "damaged"


def test_disaster_event_add_and_update():
    updater.initialize_state()
    added = updater.add_disaster_event({
        "event_id": "DRILL-TEST-99",
        "event_type": "earthquake",
        "latitude": 12.97,
        "longitude": 77.59,
        "magnitude": 6.0,
        "depth_km": 10.0,
        "place": "Drill Zone",
        "event_time": "2026-11-25T10:00:00+00:00",
        "source_updated_at": None,
        "source": "SIMULATED_DRILL",
        "source_url": None,
        "status": "simulated",
    })
    assert added["event_id"] == "DRILL-TEST-99"

    updated = updater.update_disaster_event("DRILL-TEST-99", {"magnitude": 6.4})
    assert updated["magnitude"] == 6.4
