from gis.integrations.osm_loader import load_osm_road_network
from gis.routing.astar import astar_route


def main():
    network = load_osm_road_network(13.1007, 77.5963, radius_m=2000)

    start = "17327420"
    goal = "14335147486"

    # Block every road connected to the goal
    network.edges = [
        type(edge)(
            edge.from_node,
            edge.to_node,
            edge.distance_km,
            edge.travel_time_min,
            True if edge.from_node == goal or edge.to_node == goal else edge.blocked,
            edge.road_id,
            edge.is_bidirectional,
        )
        for edge in network.edges
    ]

    result = astar_route(
        network, start, goal, metric="travel_time_min"
    )

    print("Start exists:", start in network.nodes)
    print("Goal exists:", goal in network.nodes)
    print("Route found:", result.found)
    print("Result message:", result.message)
    print("Path:", result.path)


if __name__ == "__main__":
    main()
