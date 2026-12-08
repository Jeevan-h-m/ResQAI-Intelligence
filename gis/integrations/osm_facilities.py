"""Load named emergency facilities and candidate impact zones from OpenStreetMap."""

from __future__ import annotations

import os
from typing import Iterator

import osmnx as ox
import pandas as pd

from gis.integrations.location_mapper import haversine_distance_m
from gis.integrations.osm_loader import run_overpass_with_resilience


OSM_CACHE_DIR = "data/osm_cache"
FACILITY_TAGS = {"amenity": ["hospital", "fire_station"]}
MAX_FACILITIES_PER_TYPE = 3

# Named OSM places used as candidate impact zones around an epicentre.
ZONE_TAGS = {"place": ["suburb", "neighbourhood", "quarter", "village", "town"]}
MAX_ZONES = 3

# These are planning assumptions, not live OSM capacity data.
ASSUMED_RESOURCES_BY_AMENITY = {
    "hospital": [
        {"resource_type": "ambulance", "available_quantity": 2, "unit": "vehicle"},
    ],
    "fire_station": [
        {"resource_type": "rescue_team", "available_quantity": 1, "unit": "team"},
        {"resource_type": "ambulance", "available_quantity": 1, "unit": "vehicle"},
    ],
}


def _validate_search(lat: float, lon: float, radius_m: float) -> None:
    if not (-90 <= lat <= 90):
        raise ValueError("Invalid latitude")
    if not (-180 <= lon <= 180):
        raise ValueError("Invalid longitude")
    if radius_m <= 0:
        raise ValueError("radius_m must be positive")


def _query_features(lat: float, lon: float, radius_m: float, tags: dict):
    """Run one OSMnx feature query using the shared resilient Overpass helper and cache."""
    return run_overpass_with_resilience(
        lambda: ox.features_from_point((lat, lon), tags=tags, dist=radius_m),
        cache_dir=OSM_CACHE_DIR,
        operation_name="features_from_point",
        location_label=f"near ({lat:.4f}, {lon:.4f})",
    )


def _named_feature_points(features, column: str, wanted: set[str]) -> Iterator[tuple]:
    """Yield (value, osm_element, osm_id, name, latitude, longitude).

    Rows are skipped when the tag column is missing or not wanted, the name is
    missing/blank, or the geometry is missing/empty. Polygons are reduced to a
    representative point that is guaranteed to lie inside the shape.
    """
    if features is None or features.empty:
        return

    for osm_index, row in features.iterrows():
        # Series.get safely handles a missing tag or name column.
        value = row.get(column)
        if value not in wanted:
            continue

        name = row.get("name")
        if pd.isna(name) or not str(name).strip():
            continue

        geometry = row.get("geometry")
        if geometry is None or geometry.is_empty:
            continue

        point = geometry.representative_point()
        osm_element, osm_id = (
            osm_index if isinstance(osm_index, tuple) and len(osm_index) >= 2
            else ("feature", osm_index)
        )
        yield (
            value, str(osm_element), str(osm_id), str(name).strip(),
            float(point.y), float(point.x),
        )


def load_osm_facilities(
    lat: float,
    lon: float,
    radius_m: int = 3000,
) -> list[dict]:
    """Return up to three nearest named hospitals and fire stations."""

    _validate_search(lat, lon, radius_m)
    features = _query_features(lat, lon, radius_m, FACILITY_TAGS)

    candidates = {"hospital": [], "fire_station": []}

    for amenity, osm_element, osm_id, name, latitude, longitude in (
        _named_feature_points(features, "amenity", set(candidates))
    ):
        distance = haversine_distance_m(lat, lon, latitude, longitude)

        # Defensively exclude facilities outside the requested radius.
        if distance > radius_m:
            continue

        candidates[amenity].append(
            (
                distance,
                osm_element,
                osm_id,
                {
                    "location_id": f"OSM_{osm_element}_{osm_id}",
                    "name": name,
                    "location_type": (
                        "hospital" if amenity == "hospital" else "resource_station"
                    ),
                    "latitude": latitude,
                    "longitude": longitude,
                    "node_id": None,
                    "status": "operational",
                },
            )
        )

    facilities = []
    for amenity in ("hospital", "fire_station"):
        nearest = sorted(candidates[amenity], key=lambda item: item[:3])
        facilities.extend(
            item[3] for item in nearest[:MAX_FACILITIES_PER_TYPE]
        )

    return facilities


def load_osm_impact_zones(
    lat: float,
    lon: float,
    radius_m: int = 10000,
    max_zones: int = MAX_ZONES,
) -> list[dict]:
    """Return up to ``max_zones`` named OSM places nearest to an epicentre.

    Places (suburbs, neighbourhoods, villages, towns) are used as candidate
    disaster zones. OSM says nothing about damage or population here: they are
    only named places near the epicentre, and demand is estimated elsewhere.
    """

    _validate_search(lat, lon, radius_m)
    features = _query_features(lat, lon, radius_m, ZONE_TAGS)

    candidates = []
    for _place, osm_element, osm_id, name, latitude, longitude in (
        _named_feature_points(features, "place", set(ZONE_TAGS["place"]))
    ):
        distance_m = haversine_distance_m(lat, lon, latitude, longitude)
        if distance_m > radius_m:
            continue
        candidates.append(
            (
                distance_m,
                osm_element,
                osm_id,
                {
                    "location_id": f"ZONE_OSM_{osm_element}_{osm_id}",
                    "name": name,
                    "location_type": "disaster_zone",
                    "latitude": latitude,
                    "longitude": longitude,
                    "node_id": None,
                    "status": "operational",
                    "distance_from_epicenter_km": round(distance_m / 1000.0, 3),
                },
            )
        )

    candidates.sort(key=lambda item: item[:3])
    return [item[3] for item in candidates[:max_zones]]


def build_resources_for_facilities(facilities: list[dict]) -> list[dict]:
    """Build explicitly assumed resource rows for discovered OSM facilities.

    OSM supplies facility locations, not verified resource inventories. The
    quantities below are planning assumptions and are labelled accordingly.
    """
    resources = []

    for facility in facilities:
        location_id = facility["location_id"]
        location_type = facility.get("location_type")

        if location_type == "hospital":
            amenity = "hospital"
        elif location_type == "resource_station":
            # The loader maps OSM fire stations to resource_station.
            amenity = "fire_station"
        else:
            continue

        for assumed in ASSUMED_RESOURCES_BY_AMENITY[amenity]:
            resource_type = assumed["resource_type"]
            resources.append(
                {
                    "resource_id": f"RES_{location_id}_{resource_type.upper()}",
                    "resource_type": resource_type,
                    "location_id": location_id,
                    "available_quantity": assumed["available_quantity"],
                    "status": "available",
                    "unit": assumed["unit"],
                    "quantity_source": "assumed",
                }
            )

    return resources
