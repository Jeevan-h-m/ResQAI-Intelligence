import pytest

from gis.routing.graph import RoadEdge, RoadNetwork, RoadNode
from gis.integrations.osm_closures import apply_osm_closures


@pytest.fixture
def network():
    graph = RoadNetwork(bidirectional=True)

    graph.add_node(RoadNode("A", 12.0, 77.0))
    graph.add_node(RoadNode("B", 12.0, 77.01))
    graph.add_node(RoadNode("C", 12.01, 77.0))

    graph.add_edge(
        RoadEdge(
            "A", "B",
            1.0, 5.0,
            road_id="OSM_001",
        )
    )

    graph.add_edge(
        RoadEdge(
            "B", "C",
            1.0, 4.0,
            road_id="OSM_002",
        )
    )

    return graph


def test_valid_closures_are_applied(network):
    applied, skipped = apply_osm_closures(
        network,
        {"blocked_segment_ids": ["OSM_001", "OSM_002"]},
    )

    assert applied == ["OSM_001", "OSM_002"]
    assert skipped == []

    assert network.edges[0].blocked is True
    assert network.edges[1].blocked is True


def test_unknown_segment_is_skipped(network):
    applied, skipped = apply_osm_closures(
        network,
        {"blocked_segment_ids": ["UNKNOWN_001"]},
    )

    assert applied == []
    assert skipped == ["UNKNOWN_001"]


def test_mixed_valid_and_unknown_segments(network):
    applied, skipped = apply_osm_closures(
        network,
        {
            "blocked_segment_ids": [
                "OSM_001",
                "UNKNOWN_001",
                "OSM_002",
                "UNKNOWN_002",
            ]
        },
    )

    assert applied == ["OSM_001", "OSM_002"]
    assert skipped == ["UNKNOWN_001", "UNKNOWN_002"]

    assert network.edges[0].blocked is True
    assert network.edges[1].blocked is True


def test_empty_closure_list(network):
    applied, skipped = apply_osm_closures(
        network,
        {"blocked_segment_ids": []},
    )

    assert applied == []
    assert skipped == []


def test_none_closure_state(network):
    applied, skipped = apply_osm_closures(network, None)

    assert applied == []
    assert skipped == []


def test_duplicate_segment_ids_are_processed_once(network):
    applied, skipped = apply_osm_closures(
        network,
        {
            "blocked_segment_ids": [
                "OSM_001",
                "OSM_001",
                "UNKNOWN_001",
                "UNKNOWN_001",
            ]
        },
    )

    assert applied == ["OSM_001"]
    assert skipped == ["UNKNOWN_001"]


def test_invalid_closure_state_still_raises(network):
    with pytest.raises(ValueError):
        apply_osm_closures(network, "invalid")


def test_non_string_segment_id_still_raises(network):
    with pytest.raises(ValueError):
        apply_osm_closures(
            network,
            {"blocked_segment_ids": ["OSM_001", 123]},
        )