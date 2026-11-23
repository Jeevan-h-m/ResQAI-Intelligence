import pytest

from backend.app.integrations.routing_client import _scenario_routing_radius_m


def test_scenario_radius_covers_all_locations_with_margin():
    payload = {
        "locations": [
            {"latitude": 12.9716, "longitude": 77.5946},
            {"latitude": 12.9716, "longitude": 77.6946},
        ]
    }
    radius = _scenario_routing_radius_m(payload)
    assert radius > 5000
    assert radius >= 1500


def test_scenario_radius_rejects_missing_locations():
    with pytest.raises(ValueError, match="non-empty locations"):
        _scenario_routing_radius_m({"locations": []})


def test_scenario_radius_rejects_invalid_coordinates():
    with pytest.raises(ValueError, match="out of range"):
        _scenario_routing_radius_m({"locations": [{"latitude": 91, "longitude": 0}]})


def test_scenario_radius_is_capped():
    payload = {
        "locations": [
            {"latitude": 12.0, "longitude": 77.0},
            {"latitude": 12.5, "longitude": 77.0},
        ]
    }
    with pytest.raises(ValueError, match="limit"):
        _scenario_routing_radius_m(payload)


def test_scenario_plan_sets_radius_and_snap_limit(monkeypatch):
    import backend.app.integrations.routing_client as routing_client

    captured = {}
    monkeypatch.setattr(routing_client, "load_osm_closures", lambda: {"blocked_segment_ids": []})
    monkeypatch.setattr(
        routing_client, "build_osm_response_plan",
        lambda **kwargs: captured.update(kwargs) or {"ok": True},
    )
    payload = {
        "scenario_id": "SCENARIO_X",
        "locations": [
            {"latitude": 12.9716, "longitude": 77.5946},
            {"latitude": 12.9716, "longitude": 77.6446},
        ],
    }
    routing_client.create_osm_plan(payload)

    assert captured["radius_m"] > 1500
    assert captured["max_snap_distance_m"] == routing_client.SCENARIO_MAX_SNAP_DISTANCE_M


def test_non_scenario_plan_keeps_default_behaviour(monkeypatch):
    import backend.app.integrations.routing_client as routing_client

    captured = {}
    monkeypatch.setattr(routing_client, "load_osm_closures", lambda: {"blocked_segment_ids": []})
    monkeypatch.setattr(
        routing_client, "build_osm_response_plan",
        lambda **kwargs: captured.update(kwargs) or {"ok": True},
    )
    routing_client.create_osm_plan({"locations": []})
    assert "radius_m" not in captured and "max_snap_distance_m" not in captured
