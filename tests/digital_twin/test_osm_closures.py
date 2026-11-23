import json
import pytest

from digital_twin import osm_closures
from gis.routing.graph import RoadEdge, RoadNetwork, RoadNode
from gis.integrations.osm_closures import (
    apply_osm_closures,
    route_segment_details,
)


def test_osm_closure_state_persists_and_unblocks(tmp_path, monkeypatch):
    target = tmp_path / "osm_road_closures.json"
    monkeypatch.setattr(osm_closures, "CLOSURES_FILE", target)

    segment_id = "osm:12345:100:200"
    blocked = osm_closures.set_osm_segment_blocked(segment_id, True)

    assert blocked["blocked_segment_ids"] == [segment_id]
    assert json.loads(target.read_text())["blocked_segment_ids"] == [segment_id]
    assert osm_closures.load_osm_closures()["blocked_segment_ids"] == [segment_id]

    opened = osm_closures.set_osm_segment_blocked(segment_id, False)
    assert opened["blocked_segment_ids"] == []


def test_osm_closure_rejects_non_osm_ids():
    with pytest.raises(ValueError):
        osm_closures.set_osm_segment_blocked("ROAD001", True)


def test_physical_segment_id_blocks_both_directions():
    network = RoadNetwork()
    network.add_node(RoadNode("100", 12.0, 77.0))
    network.add_node(RoadNode("200", 12.1, 77.1))
    segment_id = "osm:12345:100:200"
    network.add_edge(RoadEdge("100", "200", 1.0, 2.0, road_id=segment_id))
    network.add_edge(RoadEdge("200", "100", 1.0, 2.0, road_id=segment_id))

    changed = network.set_road_blocked(segment_id, True)

    assert changed == 2
    assert all(edge.blocked for edge in network.edges)
    assert network.set_road_blocked(segment_id, False) == 2
    assert not any(edge.blocked for edge in network.edges)


def test_planner_applies_digital_twin_closures_to_osm_graph():
    network = RoadNetwork()
    network.add_node(RoadNode("100", 12.0, 77.0))
    network.add_node(RoadNode("200", 12.1, 77.1))
    segment_id = "osm:12345:100:200"
    network.add_edge(RoadEdge("100", "200", 1.0, 2.0, road_id=segment_id))
    network.add_edge(RoadEdge("200", "100", 1.0, 2.0, road_id=segment_id))

    applied, skipped = apply_osm_closures(
        network, 
        {"blocked_segment_ids": [segment_id]},
    )

    assert applied == [segment_id]
    assert skipped == []
    assert all(edge.blocked for edge in network.edges)


def test_planner_skips_stale_or_unknown_osm_closure():
    network = RoadNetwork()
    network.add_node(RoadNode("100", 12.0, 77.0))

    applied, skipped = apply_osm_closures(
        network,
        {
            "blocked_segment_ids": [
                "osm:99999:100:200"
            ]
        },
    )

    assert applied == []
    assert skipped == ["osm:99999:100:200"]


def test_route_segment_details_exposes_stable_segment_id():
    network = RoadNetwork()
    network.add_node(RoadNode("100", 12.0, 77.0))
    network.add_node(RoadNode("200", 12.1, 77.1))
    segment_id = "osm:12345:100:200"
    network.add_edge(RoadEdge("100", "200", 1.0, 2.0, road_id=segment_id))

    details = route_segment_details(["100", "200"], [0], network)

    assert details[0]["segment_id"] == segment_id
    assert details[0]["from_node"] == "100"
    assert details[0]["to_node"] == "200"
def test_planner_skips_stale_or_unknown_osm_closure():
    network = RoadNetwork()
    network.add_node(RoadNode("100", 12.0, 77.0))

    applied, skipped = apply_osm_closures(
        network,
        {
            "blocked_segment_ids": [
                "osm:99999:100:200"
            ]
        },
    )

    assert applied == []
    assert skipped == ["osm:99999:100:200"]