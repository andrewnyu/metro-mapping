"""Threshold sensitivity of the delineated footprint.

The plausible grid is the configured POI and road bars plus or minus one POI
row and a fixed road-kilometre step. Testing all nine combinations exposes each
parameter's individual effect as well as their joint stress test. The STABLE
CORE is the intersection of all nine footprints; the SENSITIVITY ENVELOPE is
their union; the FRINGE is envelope minus core. None of these is a confidence
interval: they are robustness summaries under a declared parameter ensemble.
"""
from __future__ import annotations

from . import landvalue
from .config import merge_overrides


def threshold_sensitivity(cfg, gdf, road_step: float | None = None):
    """Return the nine footprint masks (plus core/envelope) and an area summary."""
    base_poi = float(cfg["metro"]["min_poi_per_cell"])
    base_road = float(cfg["metro"]["min_road_km_per_cell"])
    if road_step is None:
        road_step = float(cfg["metro"].get("sensitivity_road_step_km", 1.0))
    masks = {}
    for poi_shift in (-1, 0, 1):
        for road_shift in (-1, 0, 1):
            alt = merge_overrides(cfg, {"metro": {
                "min_poi_per_cell": max(0, base_poi + poi_shift),
                "min_road_km_per_cell": max(0, base_road + road_shift * road_step),
            }})
            masks[(poi_shift, road_shift)] = (
                landvalue.delineate_metro(alt, gdf).in_metro.astype(bool)
            )

    stable_core = next(iter(masks.values())).copy()
    envelope = stable_core.copy()
    for mask in list(masks.values())[1:]:
        stable_core &= mask
        envelope |= mask

    base = masks[(0, 0)]
    area = gdf["cell_area_km2"]

    def area_km2(mask):
        return float(area[mask].sum())

    base_area = area_km2(base)

    def change(mask):
        return (area_km2(mask) / base_area - 1) * 100 if base_area else None

    core_area = area_km2(stable_core)
    envelope_area = area_km2(envelope)
    summary = {
        "road_step_km": road_step,
        "poi_looser_area_change_pct": change(masks[(-1, 0)]),
        "poi_stricter_area_change_pct": change(masks[(1, 0)]),
        "road_looser_area_change_pct": change(masks[(0, -1)]),
        "road_stricter_area_change_pct": change(masks[(0, 1)]),
        "looser_area_change_pct": change(masks[(-1, -1)]),
        "stricter_area_change_pct": change(masks[(1, 1)]),
        "stable_core_cells": int(stable_core.sum()),
        "stable_core_km2": core_area,
        "stable_core_pct_of_base": 100 * core_area / base_area if base_area else None,
        "base_sensitive_cells": int((base & ~stable_core).sum()),
        "base_sensitive_km2": area_km2(base & ~stable_core),
        "possible_expansion_cells": int((envelope & ~base).sum()),
        "possible_expansion_km2": area_km2(envelope & ~base),
        "sensitivity_fringe_cells": int((envelope & ~stable_core).sum()),
        "sensitivity_fringe_km2": envelope_area - core_area,
        "sensitivity_fringe_pct_of_base": (
            100 * (envelope_area - core_area) / base_area if base_area else None
        ),
        "sensitivity_envelope_km2": envelope_area,
    }
    masks["stable_core"] = stable_core
    masks["envelope"] = envelope
    return masks, summary
