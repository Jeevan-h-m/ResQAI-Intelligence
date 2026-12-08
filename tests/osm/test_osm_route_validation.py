from gis.integrations.osm_loader import load_osm_road_network
from gis.routing.astar import astar_route


def main():
    network = load_osm_road_network(
        latitude=13.1007,
        longitude=77.5963,
        radius_m=2000,
        network_type="drive",
    )

    start = "17327420"
    goal = "14335147486"

    result = astar_route(
        network,
        start,
        goal,
        metric="travel_time_min",
    )

    assert result.found, "Route not found!"

    adjacency = network.adjacency("travel_time_min")

    valid_connections = 0
    invalid_connections = []
    calculated_cost = 0.0

    for i in range(len(result.path) - 1):
        current = result.path[i]
        next_node = result.path[i + 1]

        neighbors = adjacency.get(current, [])

        connection_found = False

        for neighbor, cost in neighbors:
            if neighbor == next_node:
                valid_connections += 1
                calculated_cost += cost
                connection_found = True
                break

        if not connection_found:
            invalid_connections.append((current, next_node))

    print("Total route connections:", len(result.path) - 1)
    print("Valid connections:", valid_connections)
    print("Invalid connections:", len(invalid_connections))

    print("\nA* travel time:", result.total_cost)
    print("Calculated travel time:", calculated_cost)

    difference = abs(result.total_cost - calculated_cost)

    print("Difference:", difference)

    assert not invalid_connections, "Invalid route connections found!"
    assert difference < 1e-9, "Travel-time calculation mismatch!"

    print("\nTEST PASSED: OSM route connectivity and cost verified.")


if __name__ == "__main__":
    main()
