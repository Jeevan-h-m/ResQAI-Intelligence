
import heapq
import unittest

from gis.routing.astar import astar_route
from gis.routing.graph import RoadEdge, RoadNetwork, RoadNode


def dijkstra_cost(network, start, goal, metric):
    graph = network.adjacency(metric)
    distances = {start: 0.0}
    queue = [(0.0, start)]

    while queue:
        cost, current = heapq.heappop(queue)

        if cost > distances.get(current, float("inf")):
            continue

        if current == goal:
            return cost

        for neighbor, edge_cost in graph[current]:
            candidate = cost + edge_cost

            if candidate < distances.get(neighbor, float("inf")):
                distances[neighbor] = candidate
                heapq.heappush(queue, (candidate, neighbor))

    return float("inf")


class AStarOptimalityTests(unittest.TestCase):
    def test_astar_matches_dijkstra_for_both_metrics(self):
        network = RoadNetwork()

        network.add_node(RoadNode("A", 12.0, 77.0))
        network.add_node(RoadNode("B", 12.0, 77.01))
        network.add_node(RoadNode("C", 12.01, 77.0))
        network.add_node(RoadNode("D", 12.01, 77.01))

        network.add_edge(
            RoadEdge("A", "B", 1.0, 5.0, road_id="AB")
        )
        network.add_edge(
            RoadEdge("A", "C", 1.0, 4.0, road_id="AC")
        )
        network.add_edge(
            RoadEdge("B", "D", 1.0, 4.0, road_id="BD")
        )
        network.add_edge(
            RoadEdge("C", "D", 1.0, 2.0, road_id="CD")
        )

        for metric in ("distance_km", "travel_time_min"):
            with self.subTest(metric=metric):
                expected = dijkstra_cost(network, "A", "D", metric)
                result = astar_route(network, "A", "D", metric)

                self.assertTrue(result.found)
                self.assertAlmostEqual(result.total_cost, expected)


if __name__ == "__main__":
    unittest.main()
