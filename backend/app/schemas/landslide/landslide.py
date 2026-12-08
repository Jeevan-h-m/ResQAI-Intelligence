from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict, field_validator

class LandslideBase(BaseModel):
    """
    Base schema for Landslide data. 
    Validates the data before it hits the database.
    """
    # Core Identifiers
    source_record_id: str = Field(
        ..., 
        description="Maps to GSI SLIDE_NO (e.g., KA/UK/48J01/2015/100)", 
        min_length=1
    )
    
    # Location Data
    latitude: float = Field(..., ge=-90, le=90, description="Latitude coordinate")
    longitude: float = Field(..., ge=-180, le=180, description="Longitude coordinate")
    state: str | None = Field(None, description="State name (e.g., Karnataka)")
    district: str | None = Field(None, description="District name")
    location_name: str | None = Field(None, description="Maps to NH_SH_LOCATION")
    toposheet: str | None = Field(None, description="Survey of India Toposheet number")
    
    # Classification & Impact
    activity: str | None = Field(None, description="Activity status (e.g., Dormant, Active)")
    style: str | None = Field(None, description="Landslide style (e.g., Single, Complex)")
    slide_type: str | None = Field(None, description="Maps to MOVEMENT_TYPE (e.g., Slide, Fall)")
    material_type: str | None = Field(None, description="Material type (e.g., Debris, Rock)")
    triggering_factor: str | None = Field(None, description="Maps to TRIGGERING (e.g., Rainfall)")
    geology: str | None = Field(None, description="Geological description")
    
    # Dimensions & Metrics
    depth_m: float | None = Field(None, description="Depth in meters")
    length_m: float | None = Field(None, description="Length in meters")
    width_m: float | None = Field(None, description="Width in meters")
    height_m: float | None = Field(None, description="Height in meters")
    area_sqm: float | None = Field(None, description="Area in square meters")
    volume_cum: float | None = Field(None, description="Volume in cubic meters")
    
    # Metadata
    citation: str | None = Field(None, description="GSI Report Citation")
    source: str = Field("GSI_Bharatlas", description="Data source provider")


class LandslideCreate(LandslideBase):
    """
    Schema used when syncing data from the GeoJSON file.
    """
    pass


class LandslideResponse(LandslideBase):
    """
    Schema used when returning data to the frontend (API response).
    """
    id: int
    created_at: datetime
    updated_at: datetime
    
    model_config = ConfigDict(from_attributes=True)

    # This validator handles timezone differences from MySQL
    @field_validator("created_at", "updated_at", mode="before")
    @classmethod
    def parse_datetime(cls, value):
        return value