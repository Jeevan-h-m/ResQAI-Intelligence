import geopandas as gpd
import pandas as pd
from shapely.geometry import Point, Polygon

from gis.integrations import osm_facilities


def test_load_osm_facilities_sorts_nearest_and_limits_each_type(monkeypatch):
    rows = [
        {"amenity": "hospital", "name": "Far Hospital",
         "geometry": Point(77.630, 12.990)},
        {"amenity": "hospital", "name": "Near Hospital",
         "geometry": Point(77.595, 12.972)},
        {"amenity": "hospital", "name": "Middle Hospital",
         "geometry": Polygon([
             (77.600, 12.970), (77.604, 12.970),
             (77.604, 12.974), (77.600, 12.974),
         ])},
        {"amenity": "hospital", "name": "Fourth Hospital",
         "geometry": Point(77.610, 12.980)},
        {"amenity": "hospital", "name": None,
         "geometry": Point(77.620, 12.990)},
        {"amenity": "fire_station", "name": "Fire Station Far",
         "geometry": Point(77.640, 12.990)},
        {"amenity": "fire_station", "name": "Fire Station Near",
         "geometry": Point(77.596, 12.973)},
        {"amenity": "fire_station", "name": "Fire Station Middle",
         "geometry": Point(77.601, 12.981)},
        {"amenity": "fire_station", "name": "Fire Station Fourth",
         "geometry": Point(77.621, 12.999)},
    ]
    index = pd.MultiIndex.from_tuples(
        [
            ("way", 101), ("node", 102), ("way", 103), ("node", 104),
            ("node", 105), ("node", 201), ("way", 202), ("node", 203),
            ("way", 204),
        ],
        names=["element", "id"],
    )
    gdf = gpd.GeoDataFrame(rows, index=index, geometry="geometry", crs="EPSG:4326")
    calls = {}

    def fake_features_from_point(point, tags, dist):
        calls.update(point=point, tags=tags, dist=dist)
        return gdf

    monkeypatch.setattr(osm_facilities.ox, "features_from_point", fake_features_from_point)
    monkeypatch.setattr(osm_facilities.os, "makedirs", lambda *a, **k: None)

    facilities = osm_facilities.load_osm_facilities(12.9716, 77.5946, 3000)

    assert calls == {
        "point": (12.9716, 77.5946),
        "tags": {"amenity": ["hospital", "fire_station"]},
        "dist": 3000,
    }
    hospitals = [x for x in facilities if x["location_type"] == "hospital"]
    fire_stations = [x for x in facilities if x["location_type"] == "resource_station"]

    assert [x["name"] for x in hospitals] == [
        "Near Hospital",
        "Middle Hospital",
        "Fourth Hospital",
    ]

    assert [x["name"] for x in fire_stations] == [
        "Fire Station Near",
        "Fire Station Middle",
    ]

    assert [x["location_id"] for x in hospitals] == [
        "OSM_node_102",
        "OSM_way_103",
        "OSM_node_104",
    ]

    assert len(hospitals) == 3
    assert len(fire_stations) == 2

    representative = rows[2]["geometry"].representative_point()
    assert hospitals[1]["latitude"] == representative.y
    assert hospitals[1]["longitude"] == representative.x

    for facility in facilities:
        assert facility["node_id"] is None
        assert facility["status"] == "operational"
        assert facility["name"]


def test_load_osm_facilities_handles_missing_columns_and_empty_features(monkeypatch):
    # Missing amenity/name columns should not raise KeyError.
    minimal = gpd.GeoDataFrame(
        {"geometry": [Point(77.595, 12.972)]},
        geometry="geometry",
        crs="EPSG:4326",
    )
    monkeypatch.setattr(
        osm_facilities.ox, "features_from_point",
        lambda *args, **kwargs: minimal,
    )
    monkeypatch.setattr(osm_facilities.os, "makedirs", lambda *a, **k: None)
    assert osm_facilities.load_osm_facilities(12.9716, 77.5946) == []

    empty = gpd.GeoDataFrame(
        {"geometry": []}, geometry="geometry", crs="EPSG:4326"
    )
    monkeypatch.setattr(
        osm_facilities.ox, "features_from_point",
        lambda *args, **kwargs: empty,
    )
    assert osm_facilities.load_osm_facilities(12.9716, 77.5946) == []


def test_build_resources_for_facilities_uses_documented_assumptions():
    facilities = [
        {"location_id": "OSM_way_101", "location_type": "hospital"},
        {"location_id": "OSM_node_201", "location_type": "resource_station"},
    ]

    resources = osm_facilities.build_resources_for_facilities(facilities)

    assert resources == [
        {
            "resource_id": "RES_OSM_way_101_AMBULANCE",
            "resource_type": "ambulance",
            "location_id": "OSM_way_101",
            "available_quantity": 2,
            "status": "available",
            "unit": "vehicle",
            "quantity_source": "assumed",
        },
        {
            "resource_id": "RES_OSM_node_201_RESCUE_TEAM",
            "resource_type": "rescue_team",
            "location_id": "OSM_node_201",
            "available_quantity": 1,
            "status": "available",
            "unit": "team",
            "quantity_source": "assumed",
        },
        {
            "resource_id": "RES_OSM_node_201_AMBULANCE",
            "resource_type": "ambulance",
            "location_id": "OSM_node_201",
            "available_quantity": 1,
            "status": "available",
            "unit": "vehicle",
            "quantity_source": "assumed",
        },
    ]
