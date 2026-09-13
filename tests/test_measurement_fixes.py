"""Regression tests for the measurement fixes behind the numerical rerun.

Covers the audit findings: directed road double counting, POI category-row
counting, fractional raster windows, stale feature caches, admin denominators,
and the GHSL validation aggregation.
"""
from types import SimpleNamespace

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import LineString, Point

from metro import data, features, ghsl, grid, pipeline, population
from metro.config import load_config
from test_delineation import cells_frame


# --- roads ---------------------------------------------------------------
def test_reciprocal_directed_edges_collapse_but_parallel_carriageways_stay():
    a = LineString([(123.90, 10.30), (123.91, 10.30)])
    b = LineString([(123.91, 10.30), (123.90, 10.30)])          # reverse direction
    c = LineString([(123.90, 10.3005), (123.91, 10.3005)])      # distinct carriageway
    roads = gpd.GeoDataFrame({"u": [1, 2, 3], "v": [2, 1, 4], "key": 0, "oneway": False,
                              "highway": "primary", "is_major": True},
                             geometry=[a, b, c], crs=4326)
    physical = features.physical_roads(roads)
    assert len(physical) == 2
    assert set(physical["u"]) == {1, 3}
    seed, g = cells_frame(1)
    utm = g.estimate_utm_crs()
    directed = features._road_density(g, roads, utm).sum()
    unique = features._road_density(g, physical, utm).sum()
    assert directed == pytest.approx(1.5 * unique, rel=1e-6)
    assert features._length_ratio(roads, physical, utm) == pytest.approx(1.5, rel=1e-6)


def test_legacy_road_layer_without_identity_still_deduplicates():
    a = LineString([(123.90, 10.30), (123.91, 10.30)])
    roads = gpd.GeoDataFrame({"highway": ["primary", "primary"], "is_major": True},
                             geometry=[a, LineString(list(a.coords)[::-1])], crs=4326)
    assert len(features.physical_roads(roads)) == 1


# --- POIs ----------------------------------------------------------------
def test_multi_category_element_counts_once_with_primary_category():
    cfg = load_config()
    idx = pd.MultiIndex.from_tuples([("node", 1), ("way", 2)], names=["element", "id"])
    raw = gpd.GeoDataFrame({"shop": ["mall", None], "amenity": ["bank", "school"]},
                           geometry=[Point(123.9, 10.3), Point(123.95, 10.35)], index=idx, crs=4326)
    pois = data._pois_from_osm_features(raw, cfg)
    assert len(pois) == 2
    mall = pois[pois["osm_element"] == "node1"].iloc[0]
    assert mall["category"] == "mall"                 # weight 1.0 beats bank 0.4
    assert set(mall["categories"].split("|")) == {"mall", "bank"}
    assert mall["weight"] == 1.0


def test_distinct_pois_fallback_merges_exact_duplicate_points():
    legacy = gpd.GeoDataFrame({"category": ["bank", "mall", "school"], "weight": [0.4, 1.0, 0.5]},
                              geometry=[Point(1, 1), Point(1, 1), Point(2, 2)], crs=4326)
    distinct, how = features.distinct_pois(legacy)
    assert how == "geometry_fallback"
    assert len(distinct) == 2
    assert distinct.loc[distinct.geometry == Point(1, 1), "category"].iloc[0] == "mall"
    tagged = legacy.assign(osm_element=["n1", "n1", "n2"])
    distinct, how = features.distinct_pois(tagged)
    assert how == "osm_element" and len(distinct) == 2


def test_feature_table_counts_distinct_establishments():
    cfg = load_config()
    seed, g = cells_frame(1)
    lat, lng = grid.cell_to_latlng(seed)
    pois = gpd.GeoDataFrame({"category": ["bank", "mall"], "weight": [0.4, 1.0]},
                            geometry=[Point(lng, lat), Point(lng, lat)], crs=4326)
    pois["lng"], pois["lat"] = lng, lat
    features._add_poi_counts(g, features.distinct_pois(pois)[0], 8, cfg)
    assert g.loc[seed, "poi_count"] == 1
    assert g.loc[seed, "poi_weighted_density"] == 1.0
    assert g.loc[seed, "poi_count_mall"] == 1 and g.loc[seed, "poi_count_bank"] == 0


# --- raster windows ------------------------------------------------------
def test_population_is_independent_of_requested_bounding_box(tmp_path):
    cfg = load_config()
    cfg["paths"]["data_dir"] = str(tmp_path)
    cfg["population"].update(cache_subdir="", raster_file="pop.tif")
    seed, g = cells_frame(2)
    lat, lng = grid.cell_to_latlng(seed)
    rng = np.random.default_rng(0)
    arr = rng.uniform(0, 5, size=(400, 400)).astype("float32")
    # 0.0003° pixels so cells hold a few hundred pixels each
    with rasterio.open(tmp_path / "pop.tif", "w", driver="GTiff", height=400, width=400,
                       count=1, dtype="float32", crs="EPSG:4326",
                       transform=from_origin(lng - 0.06, lat + 0.06, 0.0003, 0.0003)) as dst:
        dst.write(arr, 1)
    full = population.population_per_cell(cfg, g)
    subset = population.population_per_cell(cfg, g.loc[[seed]])
    assert subset.iloc[0] == pytest.approx(full.loc[seed], abs=1e-6)
    with rasterio.open(tmp_path / "pop.tif") as src:
        w = population.aligned_window(src, (lng - 0.0131, lat - 0.0071, lng + 0.0079, lat + 0.0123))
    assert float(w.col_off).is_integer() and float(w.row_off).is_integer()
    assert float(w.width).is_integer() and float(w.height).is_integer()


# --- feature cache -------------------------------------------------------
def test_stale_feature_cache_is_rejected_by_fingerprint(monkeypatch, tmp_path):
    cfg = load_config()
    cfg["paths"]["data_dir"] = str(tmp_path)
    cfg["city"]["place"] = "Testville"
    from shapely.geometry import box
    city = SimpleNamespace(source="osm", study_region=box(123.8, 10.2, 124.0, 10.4))
    _, g = cells_frame(1)
    g["data_source"] = "osm"
    assert not pipeline._cache_matches_city(g, city, "abc")          # no fingerprint column
    g["feature_fingerprint"] = "old"
    assert not pipeline._cache_matches_city(g, city, "new")          # different fingerprint
    assert pipeline._cache_matches_city(g, city, "old")
    fp1 = pipeline.feature_fingerprint(cfg, city)
    cfg["poi_categories"]["mall"]["weight"] = 0.123
    assert pipeline.feature_fingerprint(cfg, city) != fp1


# --- admin denominators --------------------------------------------------
def test_psa_land_area_lookup_and_area_accounting():
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location(
        "export_webapp", Path(__file__).resolve().parents[1] / "scripts" / "export_webapp.py")
    export = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(export)
    assert export.psa_land_area("Talibon bohol, Philippines")["admin_land_km2"] == pytest.approx(140.46)
    assert export.psa_land_area("Cebu City")["admin_land_km2"] == pytest.approx(315.0)
    assert export.psa_land_area("Nowhere City") is None

    seed, g = cells_frame(1)
    g["in_metro"] = g.index == seed
    boundary = gpd.GeoDataFrame(geometry=[g.loc[seed].geometry.buffer(-0.001)], crs=4326)
    city = SimpleNamespace(boundary=boundary)
    stats = export.footprint_geometry_stats(g, city)
    assert stats["metro_outside_admin_km2"] > 0
    assert stats["admin_land_excluded_km2"] == pytest.approx(0.0, abs=1e-6)
    assert stats["admin_land_in_grid_km2"] < stats["metro_unsmoothed_km2"]


# --- GHSL aggregation ----------------------------------------------------
def test_ghsl_builtup_fraction_and_smod_sampling(tmp_path):
    cfg = load_config()
    cfg["paths"]["data_dir"] = str(tmp_path)
    seed, g = cells_frame(0)
    g["cell_area_km2"] = population.cell_areas_km2(g).values
    lat, lng = grid.cell_to_latlng(seed)
    from pyproj import Transformer
    x, y = Transformer.from_crs(4326, ghsl.MOLLWEIDE, always_xy=True).transform(lng, lat)
    # 100 m built-up tile fully built (10,000 m² per pixel) around the cell
    n = 40
    with rasterio.open(tmp_path / "built.tif", "w", driver="GTiff", height=n, width=n, count=1,
                       dtype="uint16", crs=ghsl.MOLLWEIDE, nodata=65535,
                       transform=from_origin(x - n * 50, y + n * 50, 100, 100)) as dst:
        dst.write(np.full((n, n), 10000, dtype="uint16"), 1)
    tile = ghsl.tile_id(x, y)
    frac = ghsl.builtup_fraction_per_cell(cfg, g, tile_paths={tile: tmp_path / "built.tif"})
    assert 0.9 <= frac.iloc[0] <= 1.0
    with rasterio.open(tmp_path / "smod.tif", "w", driver="GTiff", height=3, width=3, count=1,
                       dtype="int16", crs=ghsl.MOLLWEIDE, nodata=-200,
                       transform=from_origin(x - 1500, y + 1500, 1000, 1000)) as dst:
        dst.write(np.full((3, 3), 23, dtype="int16"), 1)
    assert ghsl.smod_class_per_cell(cfg, g, smod_path=tmp_path / "smod.tif").iloc[0] == 23
    metrics = ghsl.area_metrics(pd.Series([True]), pd.Series([True]), pd.Series([1.0]))
    assert metrics["iou"] == 1.0 and metrics["commission_km2"] == 0


def test_tile_scheme_matches_known_philippine_tiles():
    from pyproj import Transformer
    x, y = Transformer.from_crs(4326, ghsl.MOLLWEIDE, always_xy=True).transform(123.89, 10.32)
    assert ghsl.tile_id(x, y) == "R8_C31"          # Cebu
    assert "R8_C31" in ghsl.tiles_for_bounds((123.7, 10.1, 124.1, 10.6))
