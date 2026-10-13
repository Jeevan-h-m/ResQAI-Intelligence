
"""Connect ResQAI simulated datasets, A* routing, and OR-Tools allocation."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from gis.data_loader import (
    load_locations,
    load_resource_requirements,
    load_resources,
    load_road_network,
)
from gis.optimization.allocator import allocate_resources
from gis.routing.graph import RoadEdge, RoadNetwork, RoadNode
from gis.routing.routing_service import RoutingService


def build_response_plan(
    data_dir: str | Path = "data/simulated",
    unified_payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if unified_payload is None:
        data_dir = Path(data_dir)
        network = load_road_network(data_dir / "road_network.json")
        locations = load_locations(data_dir / "locations.json")
        raw_resources = load_resources(data_dir / "resources.json")
        raw_demands = load_resource_requirements(
            data_dir / "resource_requirements.json"
        )
    else:
        if not isinstance(unified_payload, dict):
            raise ValueError("Payload must be a JSON object")

        road_data = unified_payload.get("road_network")
        locations = unified_payload.get("locations")
        raw_resources = unified_payload.get("resources")
        raw_demands = unified_payload.get("resource_requirements")

        if not isinstance(road_data, dict):
            raise ValueError("'road_network' must be an object")

        nodes = road_data.get("nodes")
        roads = road_data.get("roads")

        if not isinstance(nodes, list) or not isinstance(roads, list):
            raise ValueError(
                "'road_network' must contain 'nodes' and 'roads' lists"
            )
        if not isinstance(locations, list):
            raise ValueError("'locations' must be a list")
        if not isinstance(raw_resources, list):
            raise ValueError("'resources' must be a list")
        if not isinstance(raw_demands, list):
            raise ValueError("'resource_requirements' must be a list")

        network = RoadNetwork()

        for row in nodes:
            network.add_node(
                RoadNode(
                    node_id=str(row["node_id"]),
                    latitude=float(row["latitude"]),
                    longitude=float(row["longitude"]),
                )
            )

        for row in roads:
            status = str(row.get("status", "open")).lower()
            if status not in {"open", "blocked"}:
                raise ValueError(f"Unknown road status: {status}")

            network.add_edge(
                RoadEdge(
                    from_node=str(row["from_node"]),
                    to_node=str(row["to_node"]),
                    distance_km=float(row["distance_km"]),
                    travel_time_min=float(row["travel_time_min"]),
                    blocked=status == "blocked",
                    road_id=str(row["road_id"]),
                    is_bidirectional=bool(
                        row.get("is_bidirectional", True)
                    ),
                )
            )


    locations_by_id = {row["location_id"]: row for row in locations}
    router = RoutingService(network)

    # Only operational locations and currently available resources participate.
    usable_resources = []
    for row in raw_resources:
        location = locations_by_id.get(row.get("location_id"))
        if row.get("status") != "available" or not location:
            continue
        if location.get("status") != "operational" or int(row.get("available_quantity", 0)) <= 0:
            continue
        usable_resources.append({
            "resource_id": row["resource_id"],
            "resource_type": row["resource_type"],
            "location_id": row["location_id"],
            "available_quantity": int(row["available_quantity"]),
        })

    demands = []
    for row in raw_demands:
        zone = locations_by_id.get(row.get("zone_id"))
        if not zone or zone.get("status") != "operational":
            continue
        demands.append({
            "demand_id": row["requirement_id"],
            "zone_id": row["zone_id"],
            "resource_type": row["resource_type"],
            "required_quantity": int(row["required_quantity"]),
            "priority": int(row.get("priority", 1)),
        })

    # Allocator accepts integer costs. Round travel time to the nearest minute.
    # Missing keys mean no valid route, so unreachable destinations are ineligible.
    travel_costs: dict[tuple[str, str], int] = {}
    route_details: dict[str, dict[str, Any]] = {}
    for resource in usable_resources:
        source = locations_by_id[resource["location_id"]]
        for demand in demands:
            target = locations_by_id[demand["zone_id"]]
            if resource["resource_type"] != demand["resource_type"]:
                continue
            route = router.get_route(source["node_id"], target["node_id"], "travel_time_min")
            route_details[f'{resource["location_id"]}->{demand["zone_id"]}'] = route
            if route["found"]:
                travel_costs[(resource["location_id"], demand["zone_id"])] = round(
                    float(route["total_cost"])
                )

    allocation = allocate_resources(usable_resources, demands, travel_costs)
    return {
        "routing_metric": "travel_time_min",
        "routes_checked": route_details,
        "allocation": allocation,
        "notes": [
            "This is a simulated decision-support result; a human authority must approve deployments.",
            "Destinations without a valid route are excluded from allocation eligibility.",
            "Travel costs are rounded to whole minutes for the integer optimizer.",
        ],
    }


if __name__ == "__main__":
    import json
    print(json.dumps(build_response_plan(), indent=2))
