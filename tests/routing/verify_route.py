import heapq
from gis.integrations.osm_loader import load_osm_road_network
from gis.routing.astar import astar_route

network = load_osm_road_network(13.1007, 77.5963, radius_m=2000)

start = "17327420"
goal = "14335147486"

graph = network.adjacency("travel_time_min")
astar_result = astar_route(
    network, start, goal, metric="travel_time_min"
)

distances = {start: 0.0}
queue = [(0.0, start)]
visited = set()

while queue:
    cost, node = heapq.heappop(queue)

    if node in visited:
        continue

    visited.add(node)

    if node == goal:
        break

    for neighbour, weight in graph[node]:
        new_cost = cost + weight

        if new_cost < distances.get(neighbour, float("inf")):
            distances[neighbour] = new_cost
            heapq.heappush(queue, (new_cost, neighbour))

dijkstra_cost = distances.get(goal, float("inf"))

print("A* found:", astar_result.found)
print("Dijkstra reachable:", dijkstra_cost != float("inf"))
print("A* cost:", astar_result.total_cost)
print("Dijkstra cost:", dijkstra_cost)

if astar_result.found and dijkstra_cost != float("inf"):
    difference = abs(astar_result.total_cost - dijkstra_cost)
    print("Difference:", difference)
    print("Optimality verified:", difference < 1e-9)
else:
    print("Optimality verified: False")
