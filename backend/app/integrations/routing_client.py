"""Backend adapter for ResQAI GIS response planning."""

from typing import Any

from gis.resqai_planner import (
    build_response_plan,
    build_osm_response_plan,
)

from digital_twin.osm_closures import load_osm_closures


def create_simulated_plan(
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return build_response_plan(unified_payload=payload)


def create_osm_plan(
    payload: dict[str, Any],
) -> dict[str, Any]:

    # Load the latest persisted Digital Twin road closures.
    closure_state = load_osm_closures()

    # Merge closures into the submitted planning payload.
    unified_payload = {
        **payload,
        "osm_road_closures": closure_state,
    }

    return build_osm_response_plan(
        unified_payload=unified_payload
    )