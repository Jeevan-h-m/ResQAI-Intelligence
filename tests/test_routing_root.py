import unittest
from gis.routing.graph import RoadEdge, RoadNetwork, RoadNode
from gis.routing.astar import astar_route


def network():
    n = RoadNetwork(bidirectional=True)
    for node in [
        RoadNode("A", 12.0, 77.0),
        RoadNode("B", 12.0, 77.01),
        RoadNode("C", 12.01, 77.0),
        RoadNode("D", 12.01, 77.01),
    ]:
        n.add_node(node)
    n.add_edge(RoadEdge("A", "B", 1.0, 5.0, road_id="AB"))
    n.add_edge(RoadEdge("A", "C", 1.0, 4.0, road_id="AC"))
    n.add_edge(RoadEdge("B", "D", 1.0, 4.0, road_id="BD"))
    n.add_edge(RoadEdge("C", "D", 1.0, 2.0, road_id="CD"))
    return n


class RoutingTests(unittest.TestCase):
    def test_minimum_travel_time_route(self):
        result = astar_route(network(), "A", "D", "travel_time_min")
        self.assertTrue(result.found)
        self.assertEqual(result.path, ["A", "C", "D"])
        self.assertAlmostEqual(result.total_cost, 6.0)

    def test_blocked_road_uses_alternative(self):
        n = network()
        n.set_road_blocked("CD", True)
        result = astar_route(n, "A", "D", "travel_time_min")
        self.assertTrue(result.found)
        self.assertEqual(result.path, ["A", "B", "D"])
        self.assertAlmostEqual(result.total_cost, 9.0)

    def test_unreachable_destination(self):
        n = network()
        n.set_road_blocked("CD", True)
        n.set_road_blocked("BD", True)
        result = astar_route(n, "A", "D", "travel_time_min")
        self.assertFalse(result.found)

    def test_same_start_and_goal(self):
        result = astar_route(network(), "A", "A")
        self.assertEqual(result.path, ["A"])
        self.assertEqual(result.total_cost, 0.0)


if __name__ == "__main__":
    unittest.main()
