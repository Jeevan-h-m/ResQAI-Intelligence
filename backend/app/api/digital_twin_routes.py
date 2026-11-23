from fastapi import APIRouter, HTTPException

from digital_twin.builder import build_twin_state
from digital_twin.validator import validate_twin_state
from digital_twin.osm_closures import set_osm_segment_blocked


router = APIRouter(
    prefix="/api/v1/digital-twin",
    tags=["Digital Twin"],
)


@router.get("/state")
def get_digital_twin_state():
    """
    Build, validate, and return the current Digital Twin state.
    """

    try:
        state = build_twin_state()

        errors, validation_warnings = validate_twin_state(state)

        if errors:
            raise HTTPException(
                status_code=500,
                detail={
                    "message": "Digital Twin validation failed",
                    "errors": errors,
                },
            )
        state.setdefault("warnings", []).extend(validation_warnings)
        return state
    except HTTPException:
        raise

    except Exception as exc:
        import traceback
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"Unable to build Digital Twin state: {type(exc).__name__}: {exc}",
        ) from exc

@router.post("/roads/block")
def block_osm_road(payload: dict):
    """Mark one exact OSM road segment as blocked in the Digital Twin."""
    segment_id = payload.get("segment_id") if isinstance(payload, dict) else None
    try:
        state = set_osm_segment_blocked(segment_id, True)
        return {"status": "blocked", "segment_id": segment_id, **state}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/roads/unblock")
def unblock_osm_road(payload: dict):
    """Remove one exact OSM road-segment closure from the Digital Twin."""
    segment_id = payload.get("segment_id") if isinstance(payload, dict) else None
    try:
        state = set_osm_segment_blocked(segment_id, False)
        return {"status": "open", "segment_id": segment_id, **state}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
