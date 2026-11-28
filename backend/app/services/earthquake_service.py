
from datetime import datetime, timezone
from database.earthquake_repository import upsert_earthquakes
from database.earthquake_repository import get_earthquakes as get_stored_earthquakes
from database.earthquake_repository import (
    upsert_earthquakes,
    get_earthquakes as get_stored_earthquakes,
    delete_old_earthquakes,
)
from backend.app.integrations.usgs_client import fetch_earthquakes
from backend.app.schemas.earthquake import Earthquake
from database.earthquake_repository import upsert_earthquakes
from database.earthquake_repository import get_earthquakes as get_stored_earthquakes

def normalize_earthquake(feature: dict) -> Earthquake:
    """Convert one raw USGS GeoJSON feature into our ResQAI format."""

    properties = feature.get("properties") or {}
    geometry = feature.get("geometry") or {}
    coordinates = geometry.get("coordinates") or []

    if len(coordinates) < 3:
        raise ValueError("Earthquake is missing valid coordinates")

    longitude, latitude, depth_km = coordinates[:3]

    event_time_ms = properties.get("time")
    if event_time_ms is None:
        raise ValueError("Earthquake is missing its event time")

    event_time = datetime.fromtimestamp(
        event_time_ms / 1000, tz=timezone.utc
    )

    updated_ms = properties.get("updated")
    source_updated_at = (
        datetime.fromtimestamp(updated_ms / 1000, tz=timezone.utc)
        if updated_ms is not None
        else None
    )

    return Earthquake(
        source_event_id=feature.get("id"),
        magnitude=properties.get("mag"),
        place=properties.get("place"),
        latitude=latitude,
        longitude=longitude,
        depth_km=depth_km,
        event_time=event_time,
        source_updated_at=source_updated_at,
        event_status=properties.get("status"),
        source_url=properties.get("url"),
    )


def get_earthquakes() -> list[Earthquake]:
    """Fetch USGS records and normalize valid earthquake features."""

    feed = fetch_earthquakes()
    earthquakes = []

    for feature in feed.get("features", []):
        try:
            earthquakes.append(normalize_earthquake(feature))
        except (ValueError, TypeError, OverflowError):
            continue

    return earthquakes
def save_earthquakes_to_database(
    earthquakes: list[Earthquake],
) -> int:
    """Save validated earthquake records to MySQL."""

    records = []

    for earthquake in earthquakes:
        record = earthquake.model_dump()

        for field in ("event_time", "source_updated_at"):
            value = record[field]
            if value is not None and value.tzinfo is not None:
                record[field] = value.astimezone(timezone.utc).replace(
                    tzinfo=None
                )

        if record["source_url"] is not None:
            record["source_url"] = str(record["source_url"])

        records.append(record)

    return upsert_earthquakes(records)




def sync_earthquakes_to_database() -> dict:
    """Fetch, save and clean up earthquake records."""

    earthquakes = get_earthquakes()

    affected_rows = save_earthquakes_to_database(earthquakes)

    deleted_rows = delete_old_earthquakes()

    return {
        "fetched_count": len(earthquakes),
        "database_affected_rows": affected_rows,
        "deleted_old_records": deleted_rows,
    }




def get_earthquakes_from_database(
    limit: int = 500
) -> list[Earthquake]:
    """Retrieve stored earthquake records from MySQL."""

    records = get_stored_earthquakes(limit=limit)
    earthquakes = []

    for record in records:
        if record.get("event_time") is not None:
            record["event_time"] = record["event_time"].replace(
                tzinfo=timezone.utc
            )

        if record.get("source_updated_at") is not None:
            record["source_updated_at"] = record[
                "source_updated_at"
            ].replace(tzinfo=timezone.utc)

        earthquakes.append(Earthquake.model_validate(record))

    return earthquakes
