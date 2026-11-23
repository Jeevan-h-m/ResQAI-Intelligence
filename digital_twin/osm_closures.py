"""Persistence helpers for simulated OSM road-segment closures."""
from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CLOSURES_FILE = PROJECT_ROOT / "data" / "simulated" / "osm_road_closures.json"
_LOCK = RLock()


def load_osm_closures() -> dict:
    """Return the persisted closure state; missing file means no closures."""
    with _LOCK:
        if not CLOSURES_FILE.exists():
            return {"blocked_segment_ids": [], "updated_at": None}
        try:
            data = json.loads(CLOSURES_FILE.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"Unable to read OSM closure state: {exc}") from exc
        ids = data.get("blocked_segment_ids", [])
        if not isinstance(ids, list) or not all(isinstance(item, str) for item in ids):
            raise RuntimeError("Invalid OSM closure state: blocked_segment_ids must be a string list")
        return {
            "blocked_segment_ids": sorted(set(ids)),
            "updated_at": data.get("updated_at"),
        }


def set_osm_segment_blocked(segment_id: str, blocked: bool) -> dict:
    """Add/remove one OSM segment closure and atomically persist the state."""
    if not isinstance(segment_id, str) or not segment_id.startswith("osm:"):
        raise ValueError("segment_id must be a stable OSM segment ID beginning with 'osm:'")
    with _LOCK:
        state = load_osm_closures()
        blocked_ids = set(state["blocked_segment_ids"])
        if blocked:
            blocked_ids.add(segment_id)
        else:
            blocked_ids.discard(segment_id)
        updated = {
            "blocked_segment_ids": sorted(blocked_ids),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        CLOSURES_FILE.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(
            prefix="osm_road_closures_", suffix=".tmp", dir=CLOSURES_FILE.parent
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as file:
                json.dump(updated, file, indent=2)
                file.write("\n")
            os.replace(temp_name, CLOSURES_FILE)
        finally:
            if os.path.exists(temp_name):
                os.unlink(temp_name)
        return updated
