from dataclasses import replace

from gis.integrations.osm_loader import load_osm_road_network
from gis.routing.astar import astar_route
from gis.routing.graph import RoadNetwork


def main():
    network = load_osm_road_network(
        latitude=13.1007,
        longitude=77.5963,
        radius_m=2000,
        network_type="drive",
    )

    start = "17327420"
    goal = "14335147486"

    assert start in network.nodes
    assert goal in network.nodes

    # Create a separate list of edges with destination connections blocked.
    modified_edges = [
        replace(edge, blocked=True)
        if edge.from_node == goal or edge.to_node == goal
        else edge
        for edge in network.edges
    ]

    # Construct a separate test network.
    test_network = RoadNetwork(
        nodes=network.nodes,
        edges=modified_edges,
        bidirectional=network.bidirectional,
    )

    result = astar_route(
        test_network,
        start,
        goal,
        metric="travel_time_min",
    )

    print("Start node exists:", start in test_network.nodes)
    print("Goal node exists:", goal in test_network.nodes)
    print("Route found:", result.found)
    print("Message:", result.message)
    print("Path:", result.path)

    assert not result.found, "ERROR: Route found despite destination isolation!"
    assert result.path == [], "ERROR: Unexpected route path!"

    print("\nTEST PASSED: OSM unreachable destination handled correctly.")


if __name__ == "__main__":
    main()
