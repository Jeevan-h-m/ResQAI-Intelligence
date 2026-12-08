from pydantic import BaseModel

class LandslideAssessment(BaseModel):
    event_id: str
    district: str | None
    volume: float | None
    assessment: str
    reason: str
    next_action: str