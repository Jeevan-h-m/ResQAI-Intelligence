
import httpx

USGS_EARTHQUAKE_URL = (
    "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_day.geojson"
)


def fetch_earthquakes() -> dict:
    """Fetch the latest magnitude 2.5+ earthquake feed from USGS."""
    response = httpx.get(USGS_EARTHQUAKE_URL, timeout=20.0)
    response.raise_for_status()
    return response.json()
