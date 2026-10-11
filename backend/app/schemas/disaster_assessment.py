
from pydantic import BaseModel


class DisasterAssessment(BaseModel):
    event_id: str
    magnitude: float | None
    place: str | None
    assessment: str
    reason: str
    next_action: str
