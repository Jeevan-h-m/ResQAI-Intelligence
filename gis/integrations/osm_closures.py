"""Apply Digital Twin closures to an in-memory OSM routing graph."""
from __future__ import annotations

from typing import Any

from gis.routing.graph import RoadNetwork


def apply_osm_closures(
    network: RoadNetwork,
    closure_state: Any,
) -> tuple[list[str], list[str]]:
    """
    Apply persisted Digital Twin OSM segment closures.

    Returns:
        applied: Segment IDs successfully blocked in the current graph.
        skipped: Segment IDs not found in the current graph.
    """
    if closure_state is None:
        return [], []

    if isinstance(closure_state, dict):
        blocked_ids = closure_state.get("blocked_segment_ids", [])

    elif isinstance(closure_state, list):
        # Accept a list for compatibility with early Digital Twin payloads.
        blocked_ids = closure_state

    else:
        raise ValueError("'osm_road_closures' must be an object or list")

    if not isinstance(blocked_ids, list) or not all(
        isinstance(item, str) for item in blocked_ids
    ):
        raise ValueError("'blocked_segment_ids' must be a list of strings")

    applied: list[str] = []
    skipped: list[str] = []

    for segment_id in sorted(set(blocked_ids)):
        changed = network.set_road_blocked(segment_id, True)

        if changed == 0:
            skipped.append(segment_id)
            continue

        applied.append(segment_id)

    return applied, skipped

def route_segment_details(
    path: list[str], edge_indices: list[int], network: RoadNetwork
) -> list[dict[str, Any]]:
    """Return the exact OSM segments used by a route for UI selection/debugging."""
    if not path or len(edge_indices) != len(path) - 1:
        return []
    details = []
    for index, edge_index in enumerate(edge_indices):
        if edge_index < 0 or edge_index >= len(network.edges):
            raise ValueError(f"Invalid selected edge index: {edge_index}")
        edge = network.edges[edge_index]
        details.append({
            "segment_id": edge.road_id,
            "from_node": path[index],
            "to_node": path[index + 1],
            "distance_km": edge.distance_km,
            "travel_time_min": edge.travel_time_min,
            "blocked": edge.blocked,
        })
    return details
