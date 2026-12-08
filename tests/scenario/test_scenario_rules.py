"""Rule checks for Phase 3 scenario generation: priority, demand, zones, selection."""
from types import SimpleNamespace

import pytest

import gis.scenario_builder as sb
from gis.scenario_builder import _priority, build_disaster_scenario, build_drill_event


def make_event(magnitude=6.5, lat=10.0, lon=10.0):
    return {
        "source_event_id": "evt-1",
        "data_source": "USGS",
        "magnitude": magnitude,
        "place": "Test place",
        "latitude": lat,
        "longitude": lon,
    }


@pytest.mark.parametrize(
    "magnitude,distance,expected",
    [
        (7.5, 0, 5), (7.5, 30, 4),
        (6.5, 0, 4), (6.5, 30, 3),
        (5.5, 0, 3), (5.5, 30, 2),
        (4.0, 0, 2), (4.0, 30, 1),
    ],
)
def test_priority_depends_on_magnitude_and_distance(magnitude, distance, expected):
    assert _priority(magnitude, distance) == expected


def test_priority_never_exceeds_scale():
    assert all(1 <= _priority(m, d) <= 5 for m in (0.1, 5, 6, 7, 9.9) for d in (0, 5, 20, 500))


def test_small_earthquake_generates_no_demand():
    scenario = build_disaster_scenario(make_event(magnitude=2.7), [], [])
    assert scenario["resource_requirements"] == []
    assert any("below" in w for w in scenario["warnings"])


def test_demand_starts_at_magnitude_five():
    scenario = build_disaster_scenario(make_event(magnitude=5.0), [], [])
    assert {r["resource_type"] for r in scenario["resource_requirements"]} == {"ambulance", "rescue_team"}


def test_no_facilities_found_is_reported_not_silent():
    scenario = build_disaster_scenario(make_event(), [], [])
    assert scenario["facility_lookup"]["status"] == "success"
    assert scenario["facility_lookup"]["facilities_found"] == 0
    assert any("No named OpenStreetMap hospitals" in w for w in scenario["warnings"])


def test_osm_zones_are_used_when_no_known_zone_is_in_range():
    osm_zones = [
        {"location_id": "ZONE_OSM_node_2", "name": "Second", "location_type": "disaster_zone",
         "latitude": 10.05, "longitude": 10.0, "status": "operational"},
        {"location_id": "ZONE_OSM_node_1", "name": "First", "location_type": "disaster_zone",
         "latitude": 10.01, "longitude": 10.0, "status": "operational"},
        {"location_id": "ZONE_OSM_node_9", "name": "Too far", "location_type": "disaster_zone",
         "latitude": 12.0, "longitude": 10.0, "status": "operational"},
    ]
    scenario = build_disaster_scenario(make_event(magnitude=5.5), [], [], osm_zones=osm_zones,
                                       zone_lookup_status="success")
    zone_ids = [x["location_id"] for x in scenario["locations"] if x["location_type"] == "disaster_zone"]
    assert zone_ids == ["ZONE_OSM_node_1", "ZONE_OSM_node_2"]
    assert scenario["impact_model"]["zone_origin"] == "osm_named_place"
    # nearest zone is within 5 km (bonus), the other is about 5.5 km away
    by_zone = {r["zone_id"]: r["priority"] for r in scenario["resource_requirements"]}
    assert by_zone["ZONE_OSM_node_1"] == 3 and by_zone["ZONE_OSM_node_2"] == 2


def test_known_zone_takes_precedence_over_osm_zones():
    known = [{"location_id": "Z1", "name": "Z1", "location_type": "disaster_zone",
              "latitude": 10.01, "longitude": 10.0, "status": "operational"}]
    osm_zones = [{"location_id": "ZONE_OSM_node_1", "name": "N", "location_type": "disaster_zone",
                  "latitude": 10.02, "longitude": 10.0, "status": "operational"}]
    scenario = build_disaster_scenario(make_event(), known, [], osm_zones=osm_zones)
    assert [x["location_id"] for x in scenario["locations"]] == ["Z1"]
    assert scenario["impact_model"]["zone_origin"] == "known_sample_zone"


def test_drill_event_is_labelled_as_not_real():
    event = build_drill_event(12.97, 77.59, 6.4)
    scenario = build_disaster_scenario(event, [], [])
    assert scenario["event"]["data_source"] == "DRILL"
    assert "not a real earthquake" in scenario["provenance"]["earthquake"]
    assert scenario["scenario_id"].startswith("SCENARIO_DRILL_")


@pytest.mark.parametrize("lat,lon,mag", [(91, 0, 5), (0, 181, 5), (0, 0, 0), (0, 0, 11)])
def test_drill_rejects_invalid_values(lat, lon, mag):
    with pytest.raises(ValueError):
        build_drill_event(lat, lon, mag)


def _patch_usgs(monkeypatch, events):
    from backend.app.services import earthquake_service
    monkeypatch.setattr(earthquake_service, "get_earthquakes", lambda: events)
    monkeypatch.setattr(sb, "load_osm_facilities", lambda *a, **k: [])
    monkeypatch.setattr(sb, "load_osm_impact_zones", lambda *a, **k: [])


def _usgs(event_id, magnitude, lat, lon):
    return SimpleNamespace(source_event_id=event_id, magnitude=magnitude, latitude=lat,
                           longitude=lon, place="p", data_source="USGS", event_time="t")


def test_default_selection_is_worldwide_and_warns(monkeypatch, tmp_path):
    _patch_usgs(monkeypatch, [_usgs("a", 5.1, 12.9, 77.6), _usgs("b", 6.3, -40.0, 170.0)])
    (tmp_path / "locations.json").write_text('{"locations": []}', encoding="utf-8")
    scenario = sb.build_latest_disaster_scenario(data_dir=tmp_path)
    assert scenario["event"]["event_id"] == "b"
    assert scenario["event_selection"] == "usgs_highest_magnitude_worldwide"
    assert any("worldwide" in w for w in scenario["warnings"])


def test_near_region_selection_filters_by_distance(monkeypatch, tmp_path):
    _patch_usgs(monkeypatch, [_usgs("a", 5.1, 12.9, 77.6), _usgs("b", 6.3, -40.0, 170.0)])
    (tmp_path / "locations.json").write_text('{"locations": []}', encoding="utf-8")
    scenario = sb.build_latest_disaster_scenario(data_dir=tmp_path, near=(13.0, 77.5, 300))
    assert scenario["event"]["event_id"] == "a"
    assert scenario["event_selection"] == "usgs_highest_magnitude_near_region"
    with pytest.raises(ValueError, match="No USGS event"):
        sb.build_latest_disaster_scenario(data_dir=tmp_path, near=(0.0, 0.0, 50))


def test_latest_scenario_with_drill_needs_no_usgs(monkeypatch, tmp_path):
    monkeypatch.setattr(sb, "load_osm_facilities", lambda *a, **k: [])
    monkeypatch.setattr(sb, "load_osm_impact_zones", lambda *a, **k: [])
    (tmp_path / "locations.json").write_text('{"locations": []}', encoding="utf-8")
    scenario = sb.build_latest_disaster_scenario(
        data_dir=tmp_path, drill={"latitude": 12.97, "longitude": 77.59, "magnitude": 6.0})
    assert scenario["event_selection"] == "drill"
    assert scenario["resource_requirements"]


def test_zone_lookup_failure_falls_back_to_epicentre_zone(monkeypatch, tmp_path):
    monkeypatch.setattr(sb, "load_osm_facilities", lambda *a, **k: [])

    def boom(*a, **k):
        raise RuntimeError("Overpass 429")

    monkeypatch.setattr(sb, "load_osm_impact_zones", boom)
    (tmp_path / "locations.json").write_text('{"locations": []}', encoding="utf-8")
    scenario = sb.build_latest_disaster_scenario(
        data_dir=tmp_path, drill={"latitude": 12.97, "longitude": 77.59, "magnitude": 6.0})
    assert scenario["zone_lookup"]["status"] == "unavailable"
    assert scenario["impact_model"]["zone_origin"] == "generated_epicentre_zone"
