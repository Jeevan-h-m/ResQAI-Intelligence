import tempfile
import unittest
from pathlib import Path

from gis.data_loader import load_road_network
from gis.routing.routing_service import RoutingService
from gis.resqai_planner import build_response_plan


DATA_DIR = Path("data/simulated")


class DatasetIntegrationTests(unittest.TestCase):
    def test_loader_reads_real_road_ids_and_blocked_status(self):
        network = load_road_network(DATA_DIR / "road_network.json")
        self.assertEqual(len(network.nodes), 4)
        self.assertEqual(len(network.edges), 4)
        blocked = [edge for edge in network.edges if edge.road_id == "ROAD004"]
        self.assertEqual(len(blocked), 1)
        self.assertTrue(blocked[0].blocked)

    def test_actual_dataset_route_to_zone_a(self):
        network = load_road_network(DATA_DIR / "road_network.json")
        result = RoutingService(network).get_route("NODE001", "NODE003")
        self.assertTrue(result["found"])
        self.assertEqual(result["path"], ["NODE001", "NODE003"])
        self.assertAlmostEqual(result["total_cost"], 9.0)

    def test_actual_dataset_zone_b_is_unreachable(self):
        network = load_road_network(DATA_DIR / "road_network.json")
        result = RoutingService(network).get_route("NODE001", "NODE004")
        self.assertFalse(result["found"])

    def test_planner_respects_route_feasibility_and_priority(self):
        result = build_response_plan(DATA_DIR)
        allocation = result["allocation"]
        self.assertIn(allocation["status"], {"optimal", "feasible"})
        # Only 3 ambulances are available; Zone B is unreachable in this dataset.
        self.assertEqual(
            sum(a["quantity"] for a in allocation["allocations"]
                if a["zone_id"] == "LOC002"),
            2,
        )
        self.assertEqual(
            sum(a["quantity"] for a in allocation["allocations"]
                if a["zone_id"] == "LOC003"),
            0,
        )
        self.assertTrue(any(row["zone_id"] == "LOC003"
                            for row in allocation["unmet_demands"]))


if __name__ == "__main__":
    unittest.main()
