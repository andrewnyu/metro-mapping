import importlib.util
from pathlib import Path

from metro.config import load_config

from test_delineation import cells_frame


def _audit_module():
    path = Path(__file__).resolve().parents[1] / "scripts" / "audit_metros.py"
    spec = importlib.util.spec_from_file_location("audit_metros", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_threshold_sensitivity_separates_core_and_fringe():
    audit_metros = _audit_module()
    cfg = load_config()
    cfg["population"]["enabled"] = False
    cfg["metro"]["connector_gap"] = 0
    # Fixed bars so the fixture does not depend on the calibrated config values.
    cfg["metro"]["min_poi_per_cell"] = 3
    cfg["metro"]["min_road_km_per_cell"] = 4.0
    seed, gdf = cells_frame(1)
    gdf["cell_area_km2"] = 1.0
    neighbours = sorted(c for c in gdf.index if c != seed)

    # The seed survives every tested setting. Other adjacent cells enter at
    # the base or loose POI/road bars and therefore belong to the fringe.
    gdf.loc[seed, "poi_count"] = 4
    gdf.loc[neighbours[0], "poi_count"] = 3
    gdf.loc[neighbours[1], "poi_count"] = 2
    gdf.loc[neighbours[2], "road_density_km"] = 4.5
    gdf.loc[neighbours[3], "road_density_km"] = 3.5
    gdf.loc[neighbours[2:4], "establishment_access"] = 3

    masks, summary = audit_metros.threshold_sensitivity(cfg, gdf, road_step=1.0)

    assert int(masks[(0, 0)].sum()) == 3
    assert summary["stable_core_cells"] == 1
    assert summary["base_sensitive_cells"] == 2
    assert summary["possible_expansion_cells"] == 2
    assert summary["sensitivity_fringe_cells"] == 4
    assert summary["stable_core_pct_of_base"] == 100 / 3
