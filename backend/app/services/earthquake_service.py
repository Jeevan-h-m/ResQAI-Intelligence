from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

import mysql.connector

from backend.app.config import PROJECT_ROOT, get_settings
from backend.app.integrations.usgs_client import USGSFetchError, fetch_earthquakes
from backend.app.schemas.earthquake import Earthquake
from backend.app.services.runtime_store import (
    get_latest_sync_status_local,
    list_sync_history_local,
    save_sync_status_local,
)
from database.earthquake_repository import (
    delete_old_earthquakes,
    get_earthquakes as get_stored_earthquakes,
    upsert_earthquakes,
)
from database.repositories import save_sync_status_db

DEMO_EARTHQUAKES_PATH = PROJECT_ROOT / "data" / "simulated" / "demo_earthquakes.json"


class DatabaseUnavailableError(RuntimeError):
    """Raised when a configured database backend cannot be reached."""


def mysql_setup_instructions() -> str:
    settings = get_settings()
    return (
        f"Configure MySQL credentials in environment or .env "
        f"(RESQAI_DB_HOST={settings.db_host}, RESQAI_DB_PORT={settings.db_port}, "
        f"RESQAI_DB_USER={settings.db_user}, RESQAI_DB_PASSWORD=<password>, "
        f"RESQAI_DB_NAME={settings.db_name}) and initialize schema via "
        f"database/schema/schema.sql, or set RESQAI_APP_MODE=offline_demo for "
        f"offline simulation mode."
    )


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
        data_source="USGS",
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


def get_demo_earthquakes(limit: int = 500) -> list[Earthquake]:
    """Load clearly labelled simulated drill earthquake fixtures for offline demo mode."""
    if not DEMO_EARTHQUAKES_PATH.exists():
        return []
    payload = json.loads(DEMO_EARTHQUAKES_PATH.read_text(encoding="utf-8"))
    rows = payload.get("earthquakes", [])
    earthquakes = []
    for row in rows[:limit]:
        earthquakes.append(Earthquake.model_validate(row))
    return earthquakes


def get_earthquakes() -> list[Earthquake]:
    """Fetch USGS records and normalize valid earthquake features.

    In explicit offline_demo mode, returns clearly labelled simulated drill fixtures.
    When USGS is queried and fails, raises USGSFetchError rather than fabricating data.
    """
    settings = get_settings()
    if settings.app_mode == "offline_demo":
        return get_demo_earthquakes()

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


def _record_sync_attempt(
    status: str,
    records_processed: int = 0,
    records_upserted: int = 0,
    error_message: str | None = None,
) -> dict:
    record = {
        "sync_id": f"SYNC-{uuid.uuid4().hex[:10].upper()}",
        "source_name": "USGS",
        "status": status,
        "records_processed": records_processed,
        "records_upserted": records_upserted,
        "error_message": error_message,
        "synced_at": datetime.now(timezone.utc).isoformat(),
    }
    save_sync_status_local(record)
    settings = get_settings()
    if settings.app_mode != "offline_demo":
        try:
            save_sync_status_db(record)
        except mysql.connector.Error:
            pass
    return record


def get_usgs_sync_status() -> dict:
    """Return latest USGS sync status and recent history without fabricating success."""
    latest = get_latest_sync_status_local("USGS")
    history = list_sync_history_local(limit=10)
    last_success = next((item for item in history if item.get("status") == "success"), None)
    return {
        "source": "USGS",
        "latest": latest,
        "last_successful_sync": last_success["synced_at"] if last_success else None,
        "history": history,
    }


def sync_earthquakes_to_database() -> dict:
    """Fetch validated USGS earthquakes and save them to MySQL."""
    settings = get_settings()
    if settings.app_mode == "offline_demo":
        msg = (
            "USGS-to-MySQL sync is disabled in RESQAI_APP_MODE=offline_demo. "
            + mysql_setup_instructions()
        )
        _record_sync_attempt("disabled", error_message=msg)
        raise DatabaseUnavailableError(msg)

    try:
        earthquakes = get_earthquakes()
    except USGSFetchError as exc:
        _record_sync_attempt("failed", error_message=str(exc))
        raise

    try:
        affected_rows = save_earthquakes_to_database(earthquakes)
        deleted_rows = delete_old_earthquakes()
    except mysql.connector.Error as exc:
        msg = f"MySQL unavailable during earthquake sync ({exc}). {mysql_setup_instructions()}"
        _record_sync_attempt("failed", records_processed=len(earthquakes), error_message=msg)
        raise DatabaseUnavailableError(msg) from exc

    sync_record = _record_sync_attempt(
        "success",
        records_processed=len(earthquakes),
        records_upserted=affected_rows,
    )
    return {
        "fetched_count": len(earthquakes),
        "database_affected_rows": affected_rows,
        "deleted_old_records": deleted_rows,
        "sync_id": sync_record["sync_id"],
        "synced_at": sync_record["synced_at"],
    }


def get_earthquakes_from_database(
    limit: int = 500,
) -> list[Earthquake]:
    """Retrieve stored earthquake records from MySQL, or explicit offline demo fixtures."""
    settings = get_settings()
    if settings.app_mode == "offline_demo":
        return get_demo_earthquakes(limit=limit)

    try:
        records = get_stored_earthquakes(limit=limit)
    except mysql.connector.Error as exc:
        if settings.app_mode == "database" or settings.db_backend == "mysql":
            raise DatabaseUnavailableError(
                f"MySQL connection failed ({exc}). {mysql_setup_instructions()}"
            ) from exc
        # In auto mode, return clearly labelled simulated drill fixtures rather than crashing.
        return get_demo_earthquakes(limit=limit)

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
