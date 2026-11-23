from gis.integrations.osm_loader import load_osm_road_network
from gis.routing.astar import astar_route


def main():
    network = load_osm_road_network(13.1007, 77.5963, radius_m=2000)

    start = "17327420"
    goal = "14335147486"

    # Find the original route
    original = astar_route(
        network, start, goal, metric="travel_time_min"
    )

    print("Original route found:", original.found)
    print("Original route cost:", original.total_cost)

    # Block the first road in the original route
    first_edge = (original.path[0], original.path[1])

    network.edges = [
        type(edge)(
            edge.from_node,
            edge.to_node,
            edge.distance_km,
            edge.travel_time_min,
            edge.blocked or (
                edge.from_node == first_edge[0]
                and edge.to_node == first_edge[1]
            ),
            edge.road_id,
            edge.is_bidirectional,
        )
        for edge in network.edges
    ]

    # Calculate an alternative route
    alternative = astar_route(
        network, start, goal, metric="travel_time_min"
    )

    print("\nBlocked connection:", first_edge)
    print("Alternative route found:", alternative.found)
    print("Alternative route cost:", alternative.total_cost)
    print("Alternative path:", alternative.path)
    print("Same original path:", alternative.path == original.path)


if __name__ == "__main__":
    main()
