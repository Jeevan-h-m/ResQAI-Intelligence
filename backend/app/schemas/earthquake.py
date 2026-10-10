
from datetime import datetime

from pydantic import BaseModel, Field, HttpUrl


class Earthquake(BaseModel):
    source_event_id: str = Field(min_length=1)
    magnitude: float | None = None
    place: str | None = None

    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    depth_km: float | None = None

    event_time: datetime
    source_updated_at: datetime | None = None

    event_status: str | None = None
    source_url: HttpUrl | None = None
