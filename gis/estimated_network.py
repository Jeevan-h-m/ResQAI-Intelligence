"""Straight-line (estimated) road network for when OpenStreetMap is unavailable.

The network connects every location to every other location with a single
edge whose length is the great-circle distance multiplied by a detour factor.
It is an *estimate*, not real road geometry. Plans built on it are labelled
``estimated_straight_line`` so nobody mistakes them for road-accurate routes.
"""
from __future__ import annotations

from typing import Any

from gis.integrations.location_mapper import haversine_distance_m
from gis.routing.graph import RoadEdge, RoadNetwork, RoadNode

DEFAULT_DETOUR_FACTOR = 1.35   # typical road-length / straight-line ratio
DEFAULT_SPEED_KMH = 30.0       # conservative emergency-vehicle speed


def build_estimated_network(
    locations: list[dict[str, Any]],
    detour_factor: float = DEFAULT_DETOUR_FACTOR,
    speed_kmh: float = DEFAULT_SPEED_KMH,
) -> RoadNetwork:
    """Create a complete graph with one node per location."""
    if detour_factor < 1.0:
        raise ValueError("detour_factor must be >= 1.0")
    if speed_kmh <= 0:
        raise ValueError("speed_kmh must be positive")

    network = RoadNetwork()
    points: list[tuple[str, float, float]] = []
    for loc in locations:
        node_id = f"est:{loc['location_id']}"
        lat, lon = float(loc["latitude"]), float(loc["longitude"])
        network.add_node(RoadNode(node_id, lat, lon, name=str(loc.get("name") or "") or None))
        points.append((node_id, lat, lon))

    for i, (a_id, a_lat, a_lon) in enumerate(points):
        for b_id, b_lat, b_lon in points[i + 1:]:
            distance_km = haversine_distance_m(a_lat, a_lon, b_lat, b_lon) / 1000.0 * detour_factor
            network.add_edge(RoadEdge(
                from_node=a_id,
                to_node=b_id,
                distance_km=distance_km,
                travel_time_min=distance_km / speed_kmh * 60.0,
                road_id=f"estimated:{a_id}:{b_id}",
                is_bidirectional=True,
                geometry=((a_lat, a_lon), (b_lat, b_lon)),
            ))
    return network
