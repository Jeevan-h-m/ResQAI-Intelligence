import json
from pathlib import Path
from datetime import datetime, timezone

from database.earthquake_repository import get_earthquakes
from database.landslide.landslide_repository import get_landslides # <-- NEW IMPORT


# Locate the project root.
PROJECT_ROOT = Path(__file__).resolve().parent.parent

DATA_DIR = PROJECT_ROOT / "data" / "simulated"


def load_json_file(file_path):
    """Load and return JSON data from a file."""

    with file_path.open("r", encoding="utf-8") as file:
        return json.load(file)


def load_earthquake_events(limit=100):
    """
    Retrieve earthquake records from MySQL and normalize
    them for the Digital Twin state.
    """

    records = get_earthquakes(limit=limit)

    events = []

    for record in records:
        events.append({
            "event_id": record["source_event_id"],
            "event_type": "earthquake",
            "latitude": float(record["latitude"]),
            "longitude": float(record["longitude"]),
            "magnitude": (
                float(record["magnitude"])
                if record["magnitude"] is not None
                else None
            ),
            "depth_km": (
                float(record["depth_km"])
                if record["depth_km"] is not None
                else None
            ),
            "place": record["place"],
            "event_time": (
                record["event_time"].isoformat()
                if record["event_time"] is not None
                else None
            ),
            "source_updated_at": (
                record["source_updated_at"].isoformat()
                if record["source_updated_at"] is not None
                else None
            ),
            "source": "USGS",
            "source_url": record["source_url"],
            "status": record["event_status"]
        })

    return events


# NEW FUNCTION FOR LANDSLIDES
def load_landslide_events(limit=2000):
    """
    Retrieve landslide records from MySQL and normalize
    them for the Digital Twin state.
    """
    records = get_landslides(limit=limit)
    events = []

    for record in records:
        events.append({
            "event_id": str(record["id"]), # Using the DB ID as the unique event ID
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
            "source": "GSI_Bharatlas"
        })

    return events


def build_twin_state():
    """
    Build the Digital Twin state from simulated datasets
    and disaster records stored in MySQL.
    """

    road_network = load_json_file(
        DATA_DIR / "road_network.json"
    )

    locations = load_json_file(
        DATA_DIR / "locations.json"
    )

    resources = load_json_file(
        DATA_DIR / "resources.json"
    )

    requirements = load_json_file(
        DATA_DIR / "resource_requirements.json"
    )

    # Load disaster events from MySQL.
    earthquake_events = load_earthquake_events()
    landslide_events = load_landslide_events()
    
    # Combine them into one unified list
    disaster_events = earthquake_events + landslide_events

    current_time = datetime.now(timezone.utc).isoformat()

    twin_state = {
        "metadata": {
            "twin_id": "RESQAI-TWIN-001",
            "created_at": current_time,
            "last_updated_at": current_time,
            "data_mode": "mixed"
        },
        "disaster_events": disaster_events,
        "road_network": road_network,
        "locations": locations["locations"],
        "resources": resources["resources"],
        "resource_requirements": requirements[
            "resource_requirements"
        ]
    }

    return twin_state


if __name__ == "__main__":
    state = build_twin_state()

    print("Digital Twin state built successfully!")
    print(
        f"Total disaster events from MySQL: "
        f"{len(state['disaster_events'])}"
    )
    print(
        f"Road nodes: "
        f"{len(state['road_network']['nodes'])}"
    )
    print(
        f"Roads: "
        f"{len(state['road_network']['roads'])}"
    )
    print(f"Locations: {len(state['locations'])}")
    print(f"Resources: {len(state['resources'])}")
    print(
        f"Resource requirements: "
        f"{len(state['resource_requirements'])}"
    )
    print(f"Data mode: {state['metadata']['data_mode']}")