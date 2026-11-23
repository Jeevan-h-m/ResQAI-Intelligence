import heapq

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

    # A* result
    astar_result = astar_route(
        network,
        start,
        goal,
        metric="travel_time_min",
    )

    # Dijkstra implementation
    adjacency = network.adjacency("travel_time_min")

    distances = {node: float("inf") for node in network.nodes}
    distances[start] = 0

    queue = [(0, start)]

    while queue:
        current_cost, current_node = heapq.heappop(queue)

        if current_cost > distances[current_node]:
            continue

        if current_node == goal:
            break

        for neighbor, edge_cost in adjacency.get(current_node, []):
            new_cost = current_cost + edge_cost

            if new_cost < distances[neighbor]:
                distances[neighbor] = new_cost
                heapq.heappush(queue, (new_cost, neighbor))

    dijkstra_cost = distances[goal]

    print("A* travel time:", astar_result.total_cost)
    print("Dijkstra travel time:", dijkstra_cost)

    difference = abs(astar_result.total_cost - dijkstra_cost)

    print("Difference:", difference)

    assert astar_result.found, "A* failed to find route!"
    assert dijkstra_cost != float("inf"), "Dijkstra could not find a route!"
    assert difference < 1e-9, "A* and Dijkstra costs do not match!"

    print("\nTEST PASSED: A* optimality verified against Dijkstra.")


if __name__ == "__main__":
    main()
