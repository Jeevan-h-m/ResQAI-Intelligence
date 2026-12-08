"""Digital Twin state builder combining simulated datasets, MySQL records, and persisted overrides."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import mysql.connector

from backend.app.config import get_settings
from backend.app.services.runtime_store import load_twin_overrides
from database.earthquake_repository import get_earthquakes
from database.landslide.landslide_repository import get_landslides
from digital_twin.osm_closures import load_osm_closures
from digital_twin.osm_closures import load_osm_closures

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data" / "simulated"
DEMO_EARTHQUAKES_PATH = DATA_DIR / "demo_earthquakes.json"


def load_json_file(file_path):
    """Load and return JSON data from a file."""
    with file_path.open("r", encoding="utf-8") as file:
        return json.load(file)


def _load_demo_earthquake_events() -> list[dict]:
    """Load clearly labelled simulated drill earthquake fixtures for offline demo."""
    if not DEMO_EARTHQUAKES_PATH.exists():
        return []
    payload = load_json_file(DEMO_EARTHQUAKES_PATH)
    events = []
    for record in payload.get("earthquakes", []):
        events.append({
            "event_id": record["source_event_id"],
            "event_type": "earthquake",
            "latitude": float(record["latitude"]),
            "longitude": float(record["longitude"]),
            "magnitude": float(record["magnitude"]) if record.get("magnitude") is not None else None,
            "depth_km": float(record["depth_km"]) if record.get("depth_km") is not None else None,
            "place": record.get("place"),
            "event_time": record.get("event_time"),
            "source_updated_at": record.get("source_updated_at"),
            "source": record.get("data_source", "SIMULATED_DRILL"),
            "source_url": record.get("source_url"),
            "status": record.get("event_status"),
        })
    return events


def load_earthquake_events(limit=500):
    """Retrieve earthquake records from MySQL and normalize them for the Digital Twin state."""
    records = get_earthquakes(limit=limit)
    events = []

    for record in records:
        data_source = record.get("data_source")
        if not data_source:
            raise ValueError(
                f"Earthquake {record['source_event_id']} is missing its data source."
            )

        events.append({
            "event_id": record["source_event_id"],
            "event_type": "earthquake",
            "latitude": float(record["latitude"]),
            "longitude": float(record["longitude"]),
            "magnitude": float(record["magnitude"]) if record["magnitude"] is not None else None,
            "depth_km": float(record["depth_km"]) if record["depth_km"] is not None else None,
            "place": record["place"],
            "event_time": record["event_time"].isoformat() if record["event_time"] is not None else None,
            "source_updated_at": (
                record["source_updated_at"].isoformat()
                if record["source_updated_at"] is not None
                else None
            ),
            "source": data_source,
            "source_url": record["source_url"],
            "status": record["event_status"],
        })

    return events


def load_landslide_events(limit=2000):
    """Retrieve landslide records and normalize them for Digital Twin state."""
    records = get_landslides(limit=limit)
    events = []

    for record in records:
        events.append({
            "event_id": str(record["id"]),
            "source_record_id": record["source_record_id"],
            "event_type": "landslide",
            "latitude": float(record["latitude"]),
            "longitude": float(record["longitude"]),
            "district": record.get("district"),
            "location_name": record.get("location_name"),
            "volume_cum": (
                float(record["volume_cum"])
                if record["volume_cum"] is not None
                else None
            ),
            "activity": record.get("activity"),
            "slide_type": record.get("slide_type"),
            "material_type": record.get("material_type"),
            "source": "GSI_Bharatlas",
        })

    return events


def build_twin_state():
    """Build the Digital Twin state from simulated datasets, MySQL, and persisted overrides."""
    settings = get_settings()
    road_network = load_json_file(DATA_DIR / "road_network.json")
    locations = load_json_file(DATA_DIR / "locations.json")["locations"]
    resources = load_json_file(DATA_DIR / "resources.json")["resources"]
    requirements = load_json_file(DATA_DIR / "resource_requirements.json")["resource_requirements"]

    warnings = []
    data_mode = "mixed"

    if settings.app_mode == "offline_demo":
        disaster_events = _load_demo_earthquake_events()
        data_mode = "offline_demo"
        warnings.append(
            "Running in offline demonstration mode with simulated drill earthquake fixtures."
        )
    else:
        try:
            disaster_events = load_earthquake_events()
        except mysql.connector.Error as exc:
            disaster_events = []
            warnings.append(
                "Earthquake events are temporarily unavailable because the MySQL database could not be reached."
            )
            print(f"Digital Twin database warning: {exc}")
        else:
            try:
                disaster_events.extend(load_landslide_events())
            except mysql.connector.Error as exc:
                warnings.append(
                    "Landslide events are temporarily unavailable because the MySQL database could not be reached."
                )
                print(f"Digital Twin landslide warning: {exc}")

    osm_closures = load_osm_closures()
    current_time = datetime.now(timezone.utc).isoformat()
    section_timestamps = {
        "disaster_events": current_time,
        "road_network": current_time,
        "osm_road_closures": osm_closures.get("updated_at") or current_time,
        "locations": current_time,
        "resources": current_time,
        "resource_requirements": current_time,
    }

    # Apply persisted offline operational overrides if present.
    overrides = load_twin_overrides()
    if isinstance(overrides.get("resources"), list):
        resources = overrides["resources"]
    if isinstance(overrides.get("locations"), list):
        locations = overrides["locations"]
    if isinstance(overrides.get("road_network"), dict):
        road_network = overrides["road_network"]
    if isinstance(overrides.get("disaster_events"), list):
        disaster_events = overrides["disaster_events"]
    if isinstance(overrides.get("section_timestamps"), dict):
        section_timestamps.update(overrides["section_timestamps"])

    twin_state = {
        "metadata": {
            "twin_id": "RESQAI-TWIN-001",
            "created_at": overrides.get("created_at") or current_time,
            "last_updated_at": overrides.get("last_updated_at") or current_time,
            "data_mode": data_mode,
            "section_timestamps": section_timestamps,
        },
        "disaster_events": disaster_events,
        "road_network": road_network,
        "warnings": warnings,
        # These closures refer to OSM physical segments, not simulated ROAD IDs.
        "osm_road_closures": osm_closures,
        "locations": locations,
        "resources": resources,
        "resource_requirements": requirements,
    }

    return twin_state


if __name__ == "__main__":
    state = build_twin_state()
    print("Digital Twin state built successfully!")
    print(f"Earthquake events: {len(state['disaster_events'])}")
    print(f"Road nodes: {len(state['road_network']['nodes'])}")
    print(f"Roads: {len(state['road_network']['roads'])}")
    print(f"Locations: {len(state['locations'])}")
    print(f"Resources: {len(state['resources'])}")
    print(f"Resource requirements: {len(state['resource_requirements'])}")
    print(f"Data mode: {state['metadata']['data_mode']}")
