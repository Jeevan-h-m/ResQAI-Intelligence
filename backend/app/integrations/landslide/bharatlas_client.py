import json
from pathlib import Path

# Note: Added one more .parent because the file is inside integrations/landslide/
DATA_DIR = Path(__file__).resolve().parent.parent.parent.parent.parent / "data" / "landslides"
GEOJSON_FILE = DATA_DIR / "gsi_landslide_inventory.geojson"

def fetch_landslides_from_file() -> dict:
    if not GEOJSON_FILE.exists():
        raise FileNotFoundError(f"Data file missing at {GEOJSON_FILE}")
        
    with open(GEOJSON_FILE, "r", encoding="utf-8") as file:
        return json.load(file)