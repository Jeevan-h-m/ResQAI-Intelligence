import httpx

from backend.app.config import get_settings

USGS_EARTHQUAKE_URL = (
    "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_day.geojson"
)


class USGSFetchError(RuntimeError):
    """Raised when the external USGS earthquake feed cannot be reached or parsed."""


def fetch_earthquakes(url: str | None = None, timeout: float | None = None) -> dict:
    """Fetch the latest magnitude 2.5+ earthquake feed from USGS."""
    settings = get_settings()
    target_url = url or settings.usgs_feed_url or USGS_EARTHQUAKE_URL
    request_timeout = timeout if timeout is not None else settings.usgs_timeout_sec
    try:
        response = httpx.get(target_url, timeout=request_timeout)
        response.raise_for_status()
        payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise USGSFetchError(
            f"Unable to fetch earthquake feed from USGS ({target_url}): {exc}"
        ) from exc

    if not isinstance(payload, dict) or not isinstance(payload.get("features"), list):
        raise USGSFetchError("USGS response did not contain a valid GeoJSON 'features' list.")
    return payload
