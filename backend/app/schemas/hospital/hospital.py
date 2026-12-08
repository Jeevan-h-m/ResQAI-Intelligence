from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict

class HospitalBase(BaseModel):
    hospital_name: str = Field(..., min_length=2)
    hospital_type: str
    contact_number: str
    email: str | None = None
    address: str
    
    total_beds: int = Field(default=0, ge=0)
    icu_beds: int = Field(default=0, ge=0)
    available_beds: int | None = Field(default=None, ge=0)
    available_icu_beds: int | None = Field(default=None, ge=0)
    
    facilities: str | None = None
    ambulance_available: bool = False
    ambulance_count: int = Field(default=0, ge=0)
    
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)

class HospitalCreate(HospitalBase):
    pass

class HospitalResponse(HospitalBase):
    id: int
    approval_status: str
    rejection_reason: str | None = None
    submitted_at: datetime
    reviewed_at: datetime | None = None
    reviewed_by: str | None = None
    
    model_config = ConfigDict(from_attributes=True)