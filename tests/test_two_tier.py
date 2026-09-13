"""Two-tier delineation, density floor, and road travel-time layer."""
from types import SimpleNamespace

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
from shapely.geometry import LineString

from metro import grid, landvalue, traveltime
from metro.config import load_config
from test_delineation import cells_frame


def _cfg():
    cfg = load_config()
    cfg["population"]["enabled"] = True
    cfg["nightlights"]["enabled"] = False
    cfg["metro"].update(min_poi_per_cell=3, min_road_km_per_cell=1.0,
                        min_establishment_access_for_road_cell=3.0,
                        min_pop_density_for_road_cell=300, connector_gap=0)
    cfg["metro_core"] = {"min_poi_per_cell": 3, "min_road_km_per_cell": 1.0,
                         "min_pop_density_for_road_cell": 1500, "connector_gap": 0}
    return cfg


def test_density_floor_blocks_road_only_cells_in_farmland():
    cfg = _cfg()
    seed, g = cells_frame(1)
    g["is_urban_centre"] = False
    g["population"] = 0.0
    g["pop_density_km2"] = 0.0
    g.loc[seed, "poi_count"] = 3
    ribbon = next(c for c in g.index if grid.grid_distance(seed, c) == 1)
    g.loc[ribbon, "road_density_km"] = 2.0
    g.loc[ribbon, "establishment_access"] = 3.0
    out = landvalue.delineate_metro(cfg, g)
    assert out.loc[seed, "in_metro"] and not out.loc[ribbon, "in_metro"]   # 0 persons/km²
    g.loc[ribbon, "pop_density_km2"] = 350.0
    out = landvalue.delineate_metro(cfg, g)
    assert out.loc[ribbon, "in_metro"] and not out.loc[ribbon, "in_metro_core"]  # below 1,500
    g.loc[ribbon, "pop_density_km2"] = 2000.0
    assert landvalue.delineate_metro(cfg, g).loc[ribbon, "in_metro_core"]
    cfg["population"]["enabled"] = False
    g.loc[ribbon, "pop_density_km2"] = 0.0
    assert landvalue.delineate_metro(cfg, g).loc[ribbon, "in_metro"]   # floor skipped without population


def test_core_is_subset_of_extent_and_connected():
    cfg = _cfg()
    seed, g = cells_frame(3)
    g["is_urban_centre"] = False
    g["pop_density_km2"] = 0.0
    g["poi_count"] = 3                       # everything is extent-eligible
    far = next(c for c in g.index if grid.grid_distance(seed, c) == 3)
    g.loc[[seed, far], "poi_count"] = 3
    cfg["metro_core"]["min_poi_per_cell"] = 5  # nothing qualifies for the core by POI
    g.loc[seed, "poi_count"] = 5
    g.loc[far, "poi_count"] = 5               # eligible but not connected to the seed
    out = landvalue.delineate_metro(cfg, g)
    assert out["in_metro"].all()
    assert set(out.index[out["in_metro_core"]]) == {seed}
    assert not (out["in_metro_core"] & ~out["in_metro"]).any()


def test_travel_time_cut_removes_far_cells_from_extent():
    cfg = _cfg()
    seed, g = cells_frame(1)
    g["is_urban_centre"] = False
    g["pop_density_km2"] = 0.0
    g["poi_count"] = 3
    g["tt_cbd_min"] = 10.0
    far = next(c for c in g.index if grid.grid_distance(seed, c) == 1)
    g.loc[far, "tt_cbd_min"] = 90.0
    assert landvalue.delineate_metro(cfg, g)["in_metro"].all()
    cfg["metro"]["max_travel_time_min"] = 60
    out = landvalue.delineate_metro(cfg, g)
    assert not out.loc[far, "in_metro"] and out.loc[seed, "in_metro"]


def test_travel_time_uses_directed_edges_and_walks_to_nearest_node():
    cfg = load_config()
    cfg["travel_time"] = {"speeds_kph": {"primary": 60}, "default_kph": 60, "walk_kph": 4.5, "max_walk_km": 3.0}
    seed, g = cells_frame(2)
    lat, lng = grid.cell_to_latlng(seed)
    east = next(c for c in g.index if grid.grid_distance(seed, c) == 2 and grid.cell_to_latlng(c)[1] > lng + 0.01)
    elat, elng = grid.cell_to_latlng(east)
    # one-way edge FROM the far cell TO the CBD, none back
    roads = gpd.GeoDataFrame({"u": [1], "v": [2], "key": 0, "highway": ["primary"], "is_major": True},
                             geometry=[LineString([(elng, elat), (lng, lat)])], crs=4326)
    tt = traveltime.travel_time_per_cell(cfg, g, roads, (lat, lng))
    assert tt.loc[seed] == pytest.approx(0.0, abs=1e-9)
    length_km = gpd.GeoSeries([roads.geometry.iloc[0]], crs=4326).to_crs(g.estimate_utm_crs()).length.iloc[0] / 1000
    assert tt.loc[east] == pytest.approx(length_km / 60 * 60, rel=1e-6)
    # a cell with no node walks to the nearest reachable node
    ring = next(c for c in g.index if grid.grid_distance(seed, c) == 1)
    assert np.isfinite(tt.loc[ring]) and tt.loc[ring] > 0
    # reversed edge: CBD -> east only, so east cannot reach the CBD by road
    roads_rev = roads.copy(); roads_rev["u"], roads_rev["v"] = 2, 1
    roads_rev["geometry"] = [LineString([(lng, lat), (elng, elat)])]
    tt_rev = traveltime.travel_time_per_cell(cfg, g, roads_rev, (lat, lng))
    assert tt_rev.loc[east] > tt.loc[east]  # only the walking fallback remains


def test_reach_summary_counts_extent_and_core():
    cfg = load_config()
    cfg["travel_time"] = {"reach_cutoffs_min": [30, 60]}
    seed, g = cells_frame(1)
    g["cell_area_km2"] = 1.0
    g["population"] = 100.0
    g["in_metro"] = True
    g["in_metro_core"] = g.index == seed
    g["tt_cbd_min"] = 45.0
    g.loc[seed, "tt_cbd_min"] = 5.0
    s = traveltime.reach_summary(cfg, g)
    assert s["reach"]["30"]["cells"] == 1 and s["reach"]["30"]["core_cells"] == 1
    assert s["reach"]["60"]["cells"] == len(g) and s["reach"]["60"]["population"] == 100 * len(g)
