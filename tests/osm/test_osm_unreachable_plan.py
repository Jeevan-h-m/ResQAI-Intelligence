
import json
from unittest.mock import patch

from gis.resqai_planner import build_osm_response_plan
from gis.routing.graph import RoadNetwork, RoadNode


def fake_osm_network(*args, **kwargs):
    network = RoadNetwork()

    # Each location gets a valid OSM node.
    # No edges connect these nodes, so all destinations
    # are unreachable from the ambulance station.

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


if __name__ == "__main__":
    with patch(
        "gis.resqai_planner.load_osm_road_network",
        side_effect=fake_osm_network,
    ):
        result = build_osm_response_plan()

    print(json.dumps(result, indent=2))

    routes = result["routes_checked"]
    allocations = result["allocation"]["allocations"]

    assert routes, "Expected route checks"
    assert all(not route["found"] for route in routes.values()), (
        "Expected all destinations to be unreachable"
    )
    assert allocations == [], (
        "Unreachable destinations must not receive allocations"
    )

    print("\nPASS: Unreachable destinations received no allocations.")
