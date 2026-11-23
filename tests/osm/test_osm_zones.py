"""Impact-zone lookup tests that need no internet, geopandas or shapely."""
import pandas as pd

from gis.integrations import osm_facilities


class _Point:
    def __init__(self, lon, lat):
        self.x, self.y = lon, lat


class _Geom:
    """Minimal stand-in for a shapely geometry."""
    is_empty = False

    def __init__(self, lon, lat):
        self._p = _Point(lon, lat)

    def representative_point(self):
        return self._p


def _frame(rows, index):
    return pd.DataFrame(rows, index=pd.MultiIndex.from_tuples(index, names=["element", "id"]))


def test_zones_are_nearest_named_places_within_radius(monkeypatch):
    rows = [
        {"place": "suburb", "name": "Far Suburb", "geometry": _Geom(10.080, 10.0)},
        {"place": "village", "name": "Near Village", "geometry": _Geom(10.010, 10.0)},
        {"place": "town", "name": None, "geometry": _Geom(10.001, 10.0)},
        {"place": "city", "name": "Not A Zone Type", "geometry": _Geom(10.002, 10.0)},
        {"place": "quarter", "name": "Mid Quarter", "geometry": _Geom(10.030, 10.0)},
        {"place": "town", "name": "Outside Radius", "geometry": _Geom(10.500, 10.0)},
    ]
    gdf = _frame(rows, [("node", 1), ("node", 2), ("node", 3), ("node", 4), ("way", 5), ("node", 6)])
    seen = {}

    def fake(point, tags, dist):
        seen.update(point=point, tags=tags, dist=dist)
        return gdf

    monkeypatch.setattr(osm_facilities.ox, "features_from_point", fake)
    monkeypatch.setattr(osm_facilities.os, "makedirs", lambda *a, **k: None)

    zones = osm_facilities.load_osm_impact_zones(10.0, 10.0, radius_m=10000, max_zones=2)

    assert seen["point"] == (10.0, 10.0) and seen["dist"] == 10000
    assert seen["tags"] == osm_facilities.ZONE_TAGS
    assert [z["name"] for z in zones] == ["Near Village", "Mid Quarter"]
    assert [z["location_id"] for z in zones] == ["ZONE_OSM_node_2", "ZONE_OSM_way_5"]
    assert all(z["location_type"] == "disaster_zone" and z["status"] == "operational" for z in zones)
    assert zones[0]["distance_from_epicenter_km"] < zones[1]["distance_from_epicenter_km"]


def test_zones_empty_when_no_features(monkeypatch):
    monkeypatch.setattr(osm_facilities.ox, "features_from_point", lambda *a, **k: pd.DataFrame())
    monkeypatch.setattr(osm_facilities.os, "makedirs", lambda *a, **k: None)
    assert osm_facilities.load_osm_impact_zones(10.0, 10.0) == []


def test_zones_validate_inputs():
    import pytest
    with pytest.raises(ValueError):
        osm_facilities.load_osm_impact_zones(95, 0)
    with pytest.raises(ValueError):
        osm_facilities.load_osm_impact_zones(0, 0, radius_m=0)
