from fastapi import APIRouter, HTTPException

from digital_twin.builder import build_twin_state
from digital_twin.validator import validate_twin_state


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

        errors = validate_twin_state(state)

        if errors:
            raise HTTPException(
                status_code=500,
                detail={
                    "message": "Digital Twin validation failed",
                    "errors": errors,
                },
            )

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