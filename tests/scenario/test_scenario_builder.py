from datetime import datetime, timezone

import pytest

from gis.scenario_builder import build_disaster_scenario, haversine_km


def event(magnitude=6.5, lat=12.9716, lon=77.5946):
    return {
        "source_event_id": "us-test-001",
        "data_source": "USGS",
        "magnitude": magnitude,
        "place": "Test earthquake",
        "latitude": lat,
        "longitude": lon,
        "event_time": datetime(2026, 11, 24, tzinfo=timezone.utc).isoformat(),
    }


def test_haversine_distance_zero_at_same_point():
    assert haversine_km(12.0, 77.0, 12.0, 77.0) == 0


def test_scenario_reuses_nearby_zones_and_creates_demands():
    zones = [
        {"location_id": "Z1", "name": "Zone 1", "location_type": "disaster_zone",
         "latitude": 12.98, "longitude": 77.60, "status": "operational"},
        {"location_id": "Z2", "name": "Far zone", "location_type": "disaster_zone",
         "latitude": 14.0, "longitude": 79.0, "status": "operational"},
    ]
    facilities = [
        {"location_id": "H1", "name": "Hospital 1", "location_type": "hospital",
         "latitude": 12.97, "longitude": 77.59, "status": "operational"},
        {"location_id": "F1", "name": "Fire Station 1", "location_type": "resource_station",
         "latitude": 12.96, "longitude": 77.58, "status": "operational"},
    ]
    scenario = build_disaster_scenario(event(), zones, facilities)
    assert [x["location_id"] for x in scenario["locations"][:1]] == ["Z1"]
    assert "Z2" not in [x["location_id"] for x in scenario["locations"]]
    assert {x["resource_type"] for x in scenario["resources"]} == {"ambulance", "rescue_team"}
    assert scenario["resource_requirements"]
    assert all(x["quantity_source"] == "rule_based_estimate" for x in scenario["resource_requirements"])
    assert scenario["provenance"]["resource_inventory"] == "assumed; not verified by OSM"


def test_scenario_creates_epicenter_zone_when_no_existing_zone_is_nearby():
    scenario = build_disaster_scenario(event(), [], [])
    assert len(scenario["locations"]) == 1
    assert scenario["locations"][0]["location_id"] == "ZONE_us-test-001"
    assert scenario["resources"] == []
    assert scenario["resource_requirements"]
    assert all(
        row["quantity_source"] == "rule_based_estimate"
        for row in scenario["resource_requirements"]
    )


def test_scenario_rejects_missing_magnitude():
    with pytest.raises(ValueError, match="magnitude"):
        build_disaster_scenario(event(magnitude=None), [], [])


def test_demands_are_estimated_even_when_no_facilities_are_found():
    scenario = build_disaster_scenario(event(), [], [])

    assert scenario["resources"] == []
    assert scenario["resource_requirements"]
    assert {row["resource_type"] for row in scenario["resource_requirements"]} == {
        "ambulance", "rescue_team"
    }
    assert all(
        row["quantity_source"] == "rule_based_estimate"
        for row in scenario["resource_requirements"]
    )


def test_latest_scenario_survives_overpass_failure(monkeypatch, tmp_path):
    import json
    from types import SimpleNamespace

    from backend.app.services import earthquake_service
    import gis.scenario_builder as scenario_builder

    selected = SimpleNamespace(
        source_event_id="us-test-overpass",
        magnitude=6.2,
        latitude=12.9716,
        longitude=77.5946,
        place="Test earthquake",
        data_source="USGS",
        event_time="2026-11-24T00:00:00Z",
    )
    monkeypatch.setattr(earthquake_service, "get_earthquakes", lambda: [selected])
    monkeypatch.setattr(
        scenario_builder,
        "load_osm_facilities",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            RuntimeError("Overpass API returned 502 Bad Gateway")
        ),
    )
    monkeypatch.setattr(
        scenario_builder,
        "load_osm_impact_zones",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            RuntimeError("Overpass API returned 502 Bad Gateway")
        ),
    )
    (tmp_path / "locations.json").write_text(
        json.dumps({"locations": []}), encoding="utf-8"
    )

    scenario = scenario_builder.build_latest_disaster_scenario(data_dir=tmp_path)

    assert scenario["event"]["event_id"] == "us-test-overpass"
    assert scenario["facility_lookup"]["status"] == "unavailable"
    assert scenario["facility_lookup"]["facilities_found"] == 0
    assert scenario["facility_lookup"]["error"] == "OpenStreetMap facility lookup failed."
    assert scenario["resources"] == []
    assert scenario["resource_requirements"]
    assert scenario["warnings"]


def test_live_usgs_bengaluru_event_does_not_use_simulated_zones(monkeypatch):
    from types import SimpleNamespace

    from backend.app.services import earthquake_service
    import gis.scenario_builder as scenario_builder

    bengaluru_usgs = SimpleNamespace(
        source_event_id="us-bengaluru-test-001",
        magnitude=6.2,
        latitude=12.9716,
        longitude=77.5946,
        place="Bengaluru region, India",
        data_source="USGS",
        event_time="2026-11-27T00:00:00Z",
    )
    monkeypatch.setattr(earthquake_service, "get_earthquakes", lambda: [bengaluru_usgs])
    monkeypatch.setattr(
        scenario_builder,
        "load_osm_facilities",
        lambda *args, **kwargs: [
            {
                "location_id": "OSM_HOSP_BLR",
                "name": "Bengaluru OSM Hospital",
                "location_type": "hospital",
                "latitude": 12.975,
                "longitude": 77.600,
                "status": "operational",
            }
        ],
    )
    monkeypatch.setattr(
        scenario_builder,
        "load_osm_impact_zones",
        lambda *args, **kwargs: [
            {
                "location_id": "OSM_PLACE_IND",
                "name": "Indiranagar (OSM candidate)",
                "location_type": "disaster_zone",
                "latitude": 12.9784,
                "longitude": 77.6408,
                "status": "operational",
            }
        ],
    )

    scenario = scenario_builder.build_latest_disaster_scenario(data_dir="data/simulated")
    location_ids = [loc["location_id"] for loc in scenario["locations"]]

    assert "LOC002" not in location_ids
    assert "LOC003" not in location_ids
    assert "OSM_PLACE_IND" in location_ids
    assert scenario["impact_model"]["zone_origin"] == "osm_named_place"
    candidate_zone = next(loc for loc in scenario["locations"] if loc["location_id"] == "OSM_PLACE_IND")
    assert candidate_zone["zone_status"] == "candidate_area"
    assert candidate_zone["is_confirmed_affected_zone"] is False
    for key in ("earthquake", "road_network", "facilities", "zones", "resource_inventory", "demand_and_priority"):
        assert key in scenario["provenance"]
