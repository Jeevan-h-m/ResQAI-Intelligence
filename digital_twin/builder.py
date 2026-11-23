import json
from pathlib import Path
from datetime import datetime, timezone
import mysql.connector
from database.earthquake_repository import get_earthquakes
from digital_twin.osm_closures import load_osm_closures


# Locate the project root.
PROJECT_ROOT = Path(__file__).resolve().parent.parent

DATA_DIR = PROJECT_ROOT / "data" / "simulated"


def load_json_file(file_path):
    """Load and return JSON data from a file."""

    with file_path.open("r", encoding="utf-8") as file:
        return json.load(file)


def load_earthquake_events(limit=500):
    """
    Retrieve earthquake records from MySQL and normalize
    them for the Digital Twin state.
    """

    records = get_earthquakes(limit=limit)

    events = []

    for record in records:
        data_source = record.get("data_source")

        if not data_source:
            raise ValueError(
                f"Earthquake {record['source_event_id']} "
                "is missing its data source."
            )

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
            "source": data_source,
            "source_url": record["source_url"],
            "status": record["event_status"]
        })

    return events


def build_twin_state():
    """
    Build the Digital Twin state from simulated datasets
    and earthquake records stored in MySQL.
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

    # Load earthquake events from MySQL.
    warnings = []

    try:
        disaster_events = load_earthquake_events()

    except mysql.connector.Error as exc:
        disaster_events = []

        warnings.append(
            "Earthquake events are temporarily unavailable "
            "because the database could not be reached."
        )

        print(f"Digital Twin database warning: {exc}")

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
        "warnings": warnings,
        # These closures refer to OSM physical segments, not simulated ROAD IDs.
        "osm_road_closures": load_osm_closures(),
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
        f"Earthquake events from MySQL: "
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
    print("\nFirst earthquake event:")
    print(json.dumps(state["disaster_events"][0], indent=4))

    print("\nFirst road node:")
    print(json.dumps(state["road_network"]["nodes"][0], indent=4))

    print("\nFirst location:")
    print(json.dumps(state["locations"][0], indent=4))

    print("\nFirst resource:")
    print(json.dumps(state["resources"][0], indent=4))