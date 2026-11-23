"""Controlled end-to-end scenario -> OSM GIS planner -> allocator test.

OSM network loading and Digital Twin persistence are mocked; scenario creation,
location snapping, A* routing, and OR-Tools allocation remain real.
"""
import pytest

from gis.routing.graph import RoadEdge, RoadNetwork, RoadNode
from gis.scenario_builder import build_disaster_scenario
import gis.resqai_planner as planner
import backend.app.integrations.routing_client as routing_client


def test_scenario_flows_through_osm_planner_and_allocator(monkeypatch):
    event = {
        "event_id": "test-event-001",
        "data_source": "USGS",
        "magnitude": 6.2,
        "place": "Controlled Bengaluru test",
        "latitude": 13.1000,
        "longitude": 77.6000,
        "event_time": "2026-11-24T00:00:00Z",
    }
    facilities = [{
        "location_id": "OSM_node_101",
        "name": "Test Hospital",
        "location_type": "hospital",
        "latitude": 13.1010,
        "longitude": 77.6000,
        "status": "operational",
    }]

    scenario = build_disaster_scenario(event, known_locations=[], facilities=facilities)

    network = RoadNetwork()
    network.add_node(RoadNode("HOSPITAL_NODE", 13.1010, 77.6000))
    network.add_node(RoadNode("ZONE_NODE", 13.1000, 77.6000))
    network.add_edge(RoadEdge(
        "HOSPITAL_NODE", "ZONE_NODE", 0.12, 1.0,
        road_id="TEST_SEGMENT_1", is_bidirectional=True,
        geometry=((13.1010, 77.6000), (13.1000, 77.6000)),
    ))

    captured = {}

    def fake_network_loader(**kwargs):
        captured.update(kwargs)
        return network

    monkeypatch.setattr(planner, "load_osm_road_network", fake_network_loader)
    monkeypatch.setattr(routing_client, "load_osm_closures", lambda: {"blocked_segment_ids": []})

    result = routing_client.create_osm_plan(scenario)

    assert result["network"]["node_count"] == 2
    assert result["network"]["edge_count"] == 1
    assert captured["latitude"] == pytest.approx(13.1005, abs=0.001)
    assert captured["longitude"] == pytest.approx(77.6000, abs=0.001)

    routes = result["routes_checked"]
    route_key = "OSM_node_101->ZONE_test-event-001"
    assert routes[route_key]["found"] is True
    assert routes[route_key]["path"] == ["HOSPITAL_NODE", "ZONE_NODE"]
    assert routes[route_key]["coordinates"]

    allocation = result["allocation"]
    assert allocation["status"] == "optimal"
    assert any(
        row["zone_id"] == "ZONE_test-event-001" and row["quantity"] > 0
        for row in allocation["allocations"]
    )

