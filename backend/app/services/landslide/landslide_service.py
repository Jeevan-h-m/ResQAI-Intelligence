from backend.app.integrations.landslide.bharatlas_client import fetch_landslides_from_file
from backend.app.schemas.landslide.landslide import LandslideCreate, LandslideResponse
from database.landslide.landslide_repository import upsert_landslides, get_landslides

from database.landslide.landslide_repository import upsert_landslides, get_landslides, get_landslide_by_id

def clean_string(val: str | None) -> str | None:
    """Convert empty spaces from GSI data to None (null)."""
    if val is None:
        return None
    val = str(val).strip()
    return val if val else None

def clean_float(val) -> float | None:
    """Convert empty values to None, or parse as float."""
    if val is None:
        return None
    try:
        return float(val)
    except (ValueError, TypeError):
        return None

def normalize_landslide(feature: dict) -> LandslideCreate:
    """Convert a raw GeoJSON feature into our ResQAI Landslide schema."""
    props = feature.get("properties", {})
    geometry = feature.get("geometry", {})
    coords = geometry.get("coordinates", [])

    if len(coords) < 2:
        raise ValueError("Missing coordinates")

    longitude, latitude = coords[0], coords[1]

    return LandslideCreate(
        source_record_id=clean_string(props.get("SLIDE_NO")) or "UNKNOWN",
        latitude=latitude,
        longitude=longitude,
        state=clean_string(props.get("STATE")),
        district=clean_string(props.get("DISTRICT")),
        location_name=clean_string(props.get("NH_SH_LOCATION")),
        toposheet=clean_string(props.get("TOPOSHEET")),
        activity=clean_string(props.get("ACTIVITY")),
        style=clean_string(props.get("STYLE")),
        slide_type=clean_string(props.get("MOVEMENT_TYPE")),
        material_type=clean_string(props.get("MATERIAL_TYPE")),
        triggering_factor=clean_string(props.get("TRIGGERING")),
        geology=clean_string(props.get("GEOLOGY")),
        depth_m=clean_float(props.get("DEPTH")),
        length_m=clean_float(props.get("LENGTH")),
        width_m=clean_float(props.get("WIDTH")),
        height_m=clean_float(props.get("HEIGHT")),
        area_sqm=clean_float(props.get("LS_AREA")),
        volume_cum=clean_float(props.get("LS_VOLUME")),
        citation=clean_string(props.get("CITATION"))
    )

def sync_landslides_to_database() -> dict:
    """Fetch from client, filter, normalize, and save to MySQL."""
    
    # 1. Fetch (via client)
    geojson_data = fetch_landslides_from_file()
    features = geojson_data.get("features", [])
    
    valid_landslides = []
    
    # 2. Filter & Normalize
    for feature in features:
        props = feature.get("properties", {})
        
        # Only process Karnataka records for this phase
        if props.get("STATE") != "Karnataka":
            continue
            
        try:
            landslide = normalize_landslide(feature)
            valid_landslides.append(landslide.model_dump())
        except Exception as e:
            print(f"Skipping malformed record: {e}")
            continue

    # 3. Save to DB
    affected_rows = upsert_landslides(valid_landslides)
    
    return {
        "fetched_total": len(features),
        "karnataka_records_processed": len(valid_landslides),
        "database_affected_rows": affected_rows
    }

def get_landslides_from_database(limit: int = 2000) -> list[LandslideResponse]:
    """Retrieve stored landslide records from MySQL."""
    records = get_landslides(limit=limit)
    return [LandslideResponse.model_validate(record) for record in records]


# ... (keep the rest of the file the same) ...

def get_single_landslide(landslide_id: int) -> LandslideResponse | None:
    """Retrieve a single landslide record."""
    record = get_landslide_by_id(landslide_id)
    if record is None:
        return None
    return LandslideResponse.model_validate(record)