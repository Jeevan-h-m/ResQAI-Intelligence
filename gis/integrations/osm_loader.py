"""OpenStreetMap integration for the ResQAI road network."""

from __future__ import annotations

import os
from typing import Optional

import osmnx as ox

from gis.integrations.location_mapper import haversine_distance_m
from gis.routing.graph import RoadEdge, RoadNetwork, RoadNode


def load_osm_road_network(
    latitude: float,
    longitude: float,
    radius_m: int = 2000,
    network_type: str = "drive",
    fallback_speed_kmh: float = 30.0,
    cache_dir: Optional[str] = "data/osm_cache",
) -> RoadNetwork:
    """
    Download an OSM road network and convert it into ResQAI's RoadNetwork.

    Args:
        latitude: Centre latitude.
        longitude: Centre longitude.
        radius_m: Download radius in metres.
        network_type: OSMnx network type, normally 'drive'.
        fallback_speed_kmh: Used when speed data is unavailable.
        cache_dir: Directory for OSMnx cache; None disables cache.

    Returns:
        A ResQAI RoadNetwork instance.
    """

    if not (-90 <= latitude <= 90):
        raise ValueError("Invalid latitude")

    if not (-180 <= longitude <= 180):
        raise ValueError("Invalid longitude")

    if radius_m <= 0:
        raise ValueError("radius_m must be positive")

    if fallback_speed_kmh <= 0:
        raise ValueError("fallback_speed_kmh must be positive")

    if cache_dir:
        os.makedirs(cache_dir, exist_ok=True)
        ox.settings.use_cache = True
        ox.settings.cache_folder = cache_dir

    # Download the road network around the selected coordinates.
    try:
        graph = ox.graph_from_point(
            (latitude, longitude),
            dist=radius_m,
            network_type=network_type,
            simplify=True,
        )
    except Exception as exc:
        raise RuntimeError(
            f"OpenStreetMap road network unavailable near ({latitude:.4f}, {longitude:.4f}): {exc}"
        ) from exc

    # Calculate edge lengths and estimated travel times.
    graph = ox.add_edge_speeds(
        graph,
        fallback=fallback_speed_kmh,
    )
    graph = ox.add_edge_travel_times(graph)

    road_network = RoadNetwork()

    # Convert OSM nodes into ResQAI RoadNode objects.
    for node_id, data in graph.nodes(data=True):
        road_network.add_node(
            RoadNode(
                node_id=str(node_id),
                latitude=float(data["y"]),
                longitude=float(data["x"]),
                name=str(data.get("name", "")) or None,
            )
        )

    # Verify the loaded/cached network actually covers the requested coordinates.
    if road_network.nodes:
        min_dist_m = min(
            haversine_distance_m(latitude, longitude, n.latitude, n.longitude)
            for n in road_network.nodes.values()
        )
        if min_dist_m > max(float(radius_m) * 1.5, 5_000.0):
            raise ValueError(
                f"Loaded OSM network does not cover ({latitude:.4f}, {longitude:.4f}); "
                f"nearest node is {min_dist_m:.0f} m away."
            )

    # Convert OSM edges into ResQAI RoadEdge objects.
    for from_node, to_node, key, data in graph.edges(keys=True, data=True):
        # Ignore self-loop edges because RoadNetwork does not support them.
        if from_node == to_node:
            continue
        distance_m = float(data.get("length", 0.0))
        travel_time_seconds = float(data.get("travel_time", 0.0))

        distance_km = distance_m / 1000.0
        travel_time_min = travel_time_seconds / 60.0

        # A way ID alone is not unique: one OSM way can contain many edges.
        # Include the canonical endpoint pair so each physical segment has a
        # stable identifier. Canonical endpoints also let a closure affect the
        # reverse-direction edge when OSMnx represents it separately.
        raw_osmid = data.get("osmid")
        if isinstance(raw_osmid, (list, tuple, set)):
            way_id = ",".join(sorted(str(value) for value in raw_osmid))
        elif raw_osmid is None:
            way_id = f"unknown-key-{key}"
        else:
            way_id = str(raw_osmid)
        endpoint_a, endpoint_b = sorted((str(from_node), str(to_node)))
        road_id = f"osm:{way_id}:{endpoint_a}:{endpoint_b}"

        # Preserve detailed OSM road geometry.
        osm_geometry = data.get("geometry")

        if osm_geometry is not None:
            geometry = tuple(
                (float(lat), float(lon))
                for lon, lat in osm_geometry.coords
            )
        else:
            # Fallback to the two endpoint coordinates.
            geometry = (
                (
                    road_network.nodes[str(from_node)].latitude,
                    road_network.nodes[str(from_node)].longitude,
                ),
                (
                    road_network.nodes[str(to_node)].latitude,
                    road_network.nodes[str(to_node)].longitude,
                ),
            )

        road_network.add_edge(
            RoadEdge(
                from_node=str(from_node),
                to_node=str(to_node),
                distance_km=distance_km,
                travel_time_min=travel_time_min,
                blocked=False,
                road_id=road_id,
                is_bidirectional=False,
                geometry=geometry,
            )
        )

    return road_network

