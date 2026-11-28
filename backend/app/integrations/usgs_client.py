
import httpx

USGS_EARTHQUAKE_URL = (
    "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_week.geojson"
)


def fetch_earthquakes() -> dict:
    """Fetch magnitude 2.5+ earthquakes from the past seven days."""
    response = httpx.get(USGS_EARTHQUAKE_URL, timeout=20.0)
    response.raise_for_status()
    return response.json()
