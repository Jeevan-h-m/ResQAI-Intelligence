"""Stable service boundary for backend integration."""
from .astar import astar_route
from .graph import CostMetric, RoadNetwork


class RoutingService:
    def __init__(self, network: RoadNetwork, max_speed_kmh: float = 130.0):
        self.network = network
        self.max_speed_kmh = max_speed_kmh

    def get_route(
        self, start_node: str, goal_node: str,
        optimize_by: CostMetric = "travel_time_min",
    ) -> dict:
        """Return a JSON-serializable route result for the backend."""
        return astar_route(
            self.network, start_node, goal_node,
            metric=optimize_by, max_speed_kmh=self.max_speed_kmh
        ).as_dict()
