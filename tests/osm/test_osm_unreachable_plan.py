
from unittest.mock import patch

import pytest

from gis.resqai_planner import build_osm_response_plan
from gis.routing.graph import RoadNetwork, RoadNode


def fake_osm_network(*args, **kwargs):
    network = RoadNetwork()

    coordinates = [
        ("OSM001", 12.9716, 77.5946),
        ("OSM002", 12.9800, 77.5950),
        ("OSM003", 12.9850, 77.6050),
        ("OSM004", 12.9750, 77.6000),
    ]

    for node_id, lat, lon in coordinates:
        network.add_node(
            RoadNode(
                node_id=node_id,
                latitude=lat,
                longitude=lon,
            )
        )

    return network


def test_unreachable_destinations_receive_no_allocations():
    with patch(
        "gis.resqai_planner.load_osm_road_network",
        side_effect=fake_osm_network,
    ):
        result = build_osm_response_plan()

    routes = result["routes_checked"]
    allocations = result["allocation"]["allocations"]

    assert routes
    assert all(not route["found"] for route in routes.values())
    assert allocations == []
