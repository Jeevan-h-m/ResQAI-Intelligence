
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
from gis.routing.graph import RoadEdge, RoadNetwork, RoadNode

from gis.integrations.osm_loader import load_osm_road_network
from gis.integrations.location_mapper import map_locations_to_osm_nodes
from gis.routing.service import RoutingService
from gis.optimization.service import allocate_resources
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
def build_osm_response_plan(
    data_dir: str | Path = "data/simulated",
    radius_m: int = 1500,
    fallback_speed_kmh: float = 30.0,
    cache_dir: str | None = "data/osm_cache",
    max_snap_distance_m: float | None = None,
    unified_payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Build an emergency response plan using real OSM road-network data,
    A* routing, and OR-Tools resource optimization.
    """

    data_dir = Path(data_dir)

    # 1. Load input data from Digital Twin or simulated datasets.
    if unified_payload is not None:
        if not isinstance(unified_payload, dict):
            raise ValueError("Payload must be a JSON object")

        locations = unified_payload.get("locations")
        raw_resources = unified_payload.get("resources")
        raw_demands = unified_payload.get("resource_requirements")

        if not isinstance(locations, list):
            raise ValueError("'locations' must be a list")

        if not isinstance(raw_resources, list):
            raise ValueError("'resources' must be a list")

        if not isinstance(raw_demands, list):
            raise ValueError("'resource_requirements' must be a list")

    else:
        data_dir = Path(data_dir)

        locations = load_locations(data_dir / "locations.json")
        raw_resources = load_resources(data_dir / "resources.json")
        raw_demands = load_resource_requirements(
            data_dir / "resource_requirements.json"
        )
    # 2. Calculate the centre of all simulated locations.
    latitude = sum(
        float(location["latitude"]) for location in locations
    ) / len(locations)

    longitude = sum(
        float(location["longitude"]) for location in locations
    ) / len(locations)

    # 3. Load the OSM road network once.
    network = load_osm_road_network(
        latitude=latitude,
        longitude=longitude,
        radius_m=radius_m,
        fallback_speed_kmh=fallback_speed_kmh,
        cache_dir=cache_dir,
    )

    if not network.nodes:
        raise ValueError("OSM returned an empty road network")

    # 4. Map simulated locations to their nearest OSM nodes.
    mapped_locations = map_locations_to_osm_nodes(
        locations=locations,
        network=network,
        max_snap_distance_m=max_snap_distance_m,
    )

    locations_by_id = {
        location["location_id"]: location
        for location in mapped_locations
    }

    # 5. Filter operational resources.
    usable_resources = []

    for resource in raw_resources:
        location = locations_by_id.get(resource.get("location_id"))

        if resource.get("status") != "available" or not location:
            continue

        if location.get("status") != "operational":
            continue

        quantity = int(resource.get("available_quantity", 0))

        if quantity <= 0:
            continue

        usable_resources.append({
            "resource_id": resource["resource_id"],
            "resource_type": resource["resource_type"],
            "location_id": resource["location_id"],
            "available_quantity": quantity,
        })

    # 6. Filter operational disaster-zone demands.
    demands = []

    for demand in raw_demands:
        zone = locations_by_id.get(demand.get("zone_id"))

        if not zone or zone.get("status") != "operational":
            continue

        demands.append({
            "demand_id": demand["requirement_id"],
            "zone_id": demand["zone_id"],
            "resource_type": demand["resource_type"],
            "required_quantity": int(demand["required_quantity"]),
            "priority": int(demand.get("priority", 1)),
        })

    # 7. Calculate routes between compatible resource locations
    #    and disaster zones.
    router = RoutingService(network)

    travel_costs: dict[tuple[str, str], int] = {}
    route_details: dict[str, dict[str, Any]] = {}

    for resource in usable_resources:
        source = locations_by_id[resource["location_id"]]

        for demand in demands:
            if resource["resource_type"] != demand["resource_type"]:
                continue

            target = locations_by_id[demand["zone_id"]]

            route_key = (
                f'{resource["location_id"]}->{demand["zone_id"]}'
            )

            # Avoid recalculating the same location-to-zone route.
            if route_key not in route_details:
                route = router.get_route(
                    source["node_id"],
                    target["node_id"],
                    "travel_time_min",
                )
                                # Attach geographic coordinates for frontend map rendering.
                route["coordinates"] = (
                    [
                        {
                            "latitude": network.nodes[node_id].latitude,
                            "longitude": network.nodes[node_id].longitude,
                        }
                        for node_id in route["path"]
                    ]
                    if route["found"]
                    else []
                )

                route["travel_time_seconds"] = (
                    round(float(route["total_cost"]) * 60)
                    if route["found"]
                    else None
                )

                route_details[route_key] = route

            route = route_details[route_key]

            if route["found"]:
                travel_costs[
                    (resource["location_id"], demand["zone_id"])
                ] = int(route["travel_time_seconds"])

    # 8. Optimize resource allocation.
    allocation = allocate_resources(
        usable_resources,
        demands,
        travel_costs,
    )

    # 9. Return the complete response plan.
    return {
        "routing_source": "OpenStreetMap",
        "routing_metric": "travel_time_min",
        "travel_cost_unit": "seconds",

        "network": {
            "node_count": len(network.nodes),
            "edge_count": len(network.edges),
            "center": {
                "latitude": latitude,
                "longitude": longitude,
            },
            "radius_m": radius_m,
        },

        "mapped_locations": mapped_locations,
        "routes_checked": route_details,
        "allocation": allocation,

        "notes": [
            "Road network data is obtained from OpenStreetMap.",
            "Travel times are estimates, not live traffic information.",
            "Location snapping uses straight-line distance to the nearest OSM node.",
            "Destinations without a valid route are excluded from allocation eligibility.",
            "Travel costs are converted into integer seconds for optimization.",
            "A human authority must approve all emergency deployments.",
        ],
    }

if __name__ == "__main__":
    import json
    print(json.dumps(build_response_plan(), indent=2))
