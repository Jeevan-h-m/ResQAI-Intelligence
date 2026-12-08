import heapq

from gis.integrations.osm_loader import load_osm_road_network
from gis.routing.astar import astar_route


def dijkstra(graph, start, goal):
    distances = {start: 0.0}
    queue = [(0.0, start)]
    visited = set()

    while queue:
        cost, node = heapq.heappop(queue)

        if node in visited:
            continue

        visited.add(node)

        if node == goal:
            return cost

        for neighbour, weight in graph[node]:
            new_cost = cost + weight

            if new_cost < distances.get(neighbour, float("inf")):
                distances[neighbour] = new_cost
                heapq.heappush(queue, (new_cost, neighbour))

    return float("inf")


def main():
    network = load_osm_road_network(
        13.1007, 77.5963, radius_m=2000
    )

    start = "17327420"
    goal = "14335147486"

    for metric in ["distance_km", "travel_time_min"]:
        result = astar_route(
            network, start, goal, metric=metric
        )

        graph = network.adjacency(metric)
        optimal_cost = dijkstra(graph, start, goal)
        difference = abs(result.total_cost - optimal_cost)

        print(f"\n===== {metric} =====")
        print("A* cost:", result.total_cost)
        print("Dijkstra cost:", optimal_cost)
        print("Difference:", difference)
        print("Optimality verified:", difference < 1e-9)


if __name__ == "__main__":
    main()
