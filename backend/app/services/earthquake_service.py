
from datetime import datetime, timezone

from backend.app.integrations.usgs_client import fetch_earthquakes
from backend.app.schemas.earthquake import Earthquake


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
