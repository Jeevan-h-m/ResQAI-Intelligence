"""Load ResQAI simulated JSON datasets into validated Python objects."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from gis.routing.graph import RoadEdge, RoadNetwork, RoadNode


def _read_json(path: str | Path) -> dict[str, Any]:
    file_path = Path(path)
    with file_path.open("r", encoding="utf-8-sig") as file:
        data = json.load(file)
    if not isinstance(data, dict):
        raise ValueError(f"{file_path} must contain a JSON object")
    return data


def load_road_network(path: str | Path) -> RoadNetwork:
    """Load nodes and roads from Manoj's road_network.json schema."""
    data = _read_json(path)
    if not isinstance(data.get("nodes"), list) or not isinstance(data.get("roads"), list):
        raise ValueError("road network JSON must contain 'nodes' and 'roads' lists")

    network = RoadNetwork()
    for row in data["nodes"]:
        network.add_node(RoadNode(
            node_id=str(row["node_id"]),
            latitude=float(row["latitude"]),
            longitude=float(row["longitude"]),
        ))

    for row in data["roads"]:
        status = str(row.get("status", "open")).lower()
        if status not in {"open", "blocked"}:
            raise ValueError(f"Unknown road status {status!r} for {row.get('road_id')}")
        network.add_edge(RoadEdge(
            from_node=str(row["from_node"]),
            to_node=str(row["to_node"]),
            distance_km=float(row["distance_km"]),
            travel_time_min=float(row["travel_time_min"]),
            blocked=(status == "blocked"),
            road_id=str(row["road_id"]),
            is_bidirectional=bool(row.get("is_bidirectional", True)),
        ))
    return network


def load_locations(path: str | Path) -> list[dict[str, Any]]:
    data = _read_json(path)
    rows = data.get("locations")
    if not isinstance(rows, list):
        raise ValueError("locations JSON must contain a 'locations' list")
    return rows


def load_resources(path: str | Path) -> list[dict[str, Any]]:
    data = _read_json(path)
    rows = data.get("resources")
    if not isinstance(rows, list):
        raise ValueError("resources JSON must contain a 'resources' list")
    return rows


def load_resource_requirements(path: str | Path) -> list[dict[str, Any]]:
    data = _read_json(path)
    rows = data.get("resource_requirements")
    if not isinstance(rows, list):
        raise ValueError("requirements JSON must contain a 'resource_requirements' list")
    return rows
