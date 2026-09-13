"""End-to-end pipeline glue: data -> grid -> features (cached) -> model.

The expensive part (OSM fetch + feature engineering) is cached to GeoParquet
keyed on city + buffer + H3 resolution. The model layer is cheap and runs
fresh every call so the app's weight sliders are interactive.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import geopandas as gpd
from shapely.geometry.base import BaseGeometry

from . import features as feat
from . import grid
from . import economics
from . import landvalue
from . import pricing
from . import rasters
from . import traveltime
from .config import Config
from .data import CityData, layer_paths, load_city_data

# Bump when feature semantics change so stale cached tables rebuild from the
# cached raw OSM layers instead of silently carrying old measurements.
#   v2: physical (deduplicated) road length, distinct-establishment counts.
FEATURE_VERSION = 2
# Config sections that change feature values. Delineation thresholds are
# excluded because the model stage always runs fresh.
FEATURE_CONFIG_KEYS = ("grid", "poi_categories", "roads", "water", "cbd")


def _file_identity(path: Path) -> dict | None:
    if not path.exists():
        return None
    return {"name": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def feature_fingerprint(cfg: Config, city: CityData) -> str:
    """Hash of everything that determines the cached feature table."""
    signature = {
        "feature_version": FEATURE_VERSION,
        "config": {k: cfg.get(k) for k in FEATURE_CONFIG_KEYS},
        "establishment_decay_km": cfg["landvalue"]["decay_scale_km"].get("establishment", 1.5),
        "source": city.source,
        "layers": {k: _file_identity(v) for k, v in layer_paths(cfg).items()}
        if city.source == "osm" else "synthetic",
    }
    return hashlib.sha256(
        json.dumps(signature, sort_keys=True, default=str).encode()).hexdigest()[:24]


def features_path(cfg: Config, synthetic: bool = False) -> Path:
    slug = cfg.city_cache_slug()
    res = cfg["grid"]["h3_resolution"]
    buf = cfg["city"]["study_buffer_km"]
    tag = "_synth" if synthetic else ""
    return cfg.data_dir / f"{slug}_features_res{res}_{buf:g}km{tag}.parquet"


def build_features(cfg: Config, city: CityData, progress=None) -> gpd.GeoDataFrame:
    cells = grid.build_grid(city.study_region, cfg["grid"]["h3_resolution"])
    gdf = feat.build_features(cfg, city, cells, progress=progress)
    # Persist scalars into columns so they survive a parquet round-trip.
    cbd_lat, cbd_lng = gdf.attrs.get("cbd", (gdf.lat.mean(), gdf.lng.mean()))
    gdf["cbd_lat"] = cbd_lat
    gdf["cbd_lng"] = cbd_lng
    gdf["n_grid_cells"] = gdf.attrs.get("n_grid_cells", len(gdf))
    gdf["n_water_excluded"] = gdf.attrs.get("n_water_excluded", 0)
    gdf["data_source"] = city.source
    gdf["cache_place"] = cfg["city"]["place"]
    gdf["cache_osm_id"] = cfg["city"].get("osm_id")
    gdf["feature_version"] = FEATURE_VERSION
    gdf["feature_fingerprint"] = feature_fingerprint(cfg, city)
    for key in ("poi_identity", "poi_rows", "poi_elements", "road_length_inflation"):
        gdf[key] = gdf.attrs.get(key)
    return gdf


def _cache_matches_city(gdf: gpd.GeoDataFrame, city: CityData,
                        fingerprint: str | None = None) -> bool:
    """Reject stale caches: synthetic fallback, geocode misses, old semantics.

    A table built by an older feature version, from different raw layers, or
    under a different feature configuration is rebuilt rather than reused, so
    published numbers cannot silently come from an outdated measurement.
    """
    if city.source == "synthetic":
        return "data_source" in gdf.columns and bool((gdf["data_source"] == "synthetic").any())
    if "data_source" in gdf.columns and not bool((gdf["data_source"] == city.source).all()):
        return False
    if gdf.empty:
        return False
    if fingerprint is not None:
        if "feature_fingerprint" not in gdf.columns:
            return False
        if str(gdf["feature_fingerprint"].iloc[0]) != fingerprint:
            return False
    cache_geom: BaseGeometry = gdf.geometry.union_all()
    return bool(cache_geom.intersects(city.study_region))


def load_or_build_features(
    cfg: Config, rebuild: bool = False, force_synthetic: bool = False, progress=None
) -> tuple[gpd.GeoDataFrame, CityData]:
    city = load_city_data(cfg, use_cache=not rebuild,
                          force_synthetic=force_synthetic, progress=progress)
    path = features_path(cfg, synthetic=force_synthetic)
    if path.exists() and not rebuild:
        if progress is not None:
            progress(0.85, "Loading cached feature table…")
        gdf = gpd.read_parquet(path).set_index("h3", drop=False)
        if not _cache_matches_city(gdf, city, feature_fingerprint(cfg, city)):
            if progress is not None:
                progress(0.86, "Cached features are stale for this city/version; rebuilding…")
            gdf = build_features(cfg, city, progress=progress)
            if city.source == "osm" or force_synthetic:
                gdf.to_parquet(path)
    else:
        gdf = build_features(cfg, city, progress=progress)
        if city.source == "osm" or force_synthetic:
            gdf.to_parquet(path)
    if progress is not None:
        progress(0.90, "OSM features ready")
    # Restore scalars into attrs for the model / reporting stages.
    if "cbd_lat" in gdf.columns:
        gdf.attrs["cbd"] = (float(gdf["cbd_lat"].iloc[0]), float(gdf["cbd_lng"].iloc[0]))
    if "n_grid_cells" in gdf.columns:
        gdf.attrs["n_grid_cells"] = int(gdf["n_grid_cells"].iloc[0])
        gdf.attrs["n_water_excluded"] = int(gdf["n_water_excluded"].iloc[0])
    for key in ("feature_version", "feature_fingerprint", "poi_identity",
                "poi_rows", "poi_elements", "road_length_inflation"):
        if key in gdf.columns:
            value = gdf[key].iloc[0]
            missing = value is None or (isinstance(value, float) and value != value)
            if not missing and hasattr(value, "item"):
                value = value.item()  # numpy scalar -> plain Python (JSON-safe)
            gdf.attrs[key] = None if missing else value
    return gdf, city


def run(cfg: Config, rebuild: bool = False, force_synthetic: bool = False, progress=None):
    """Full pipeline returning the modelled cell GeoDataFrame + city layers."""
    gdf, city = load_or_build_features(
        cfg, rebuild=rebuild, force_synthetic=force_synthetic, progress=progress)
    gdf = rasters.attach_rasters(
        cfg, gdf, synthetic=city.source == "synthetic", rebuild=rebuild,
        progress=(lambda f, m: progress(0.90 + f * 0.06, m)) if progress else None)
    gdf = traveltime.attach_travel_time(
        cfg, gdf, city, rebuild=rebuild,
        progress=(lambda f, m: progress(0.96 + f * 0.02, m)) if progress else None)
    gdf = landvalue.run_model(cfg, gdf)
    gdf = economics.attach_area_features(cfg, gdf)
    gdf = pricing.apply_price_model(cfg, gdf)
    return gdf, city


def output_paths(cfg: Config, synthetic: bool = False) -> dict[str, Path]:
    slug = cfg.city_cache_slug()
    res = cfg["grid"]["h3_resolution"]
    tag = "_synth" if synthetic else ""
    return {
        "geojson": cfg.data_dir / f"{slug}_metro_res{res}{tag}.geojson",
        "map": cfg.data_dir / f"{slug}_context_map_res{res}{tag}.html",
    }


def build_context_outputs(cfg: Config, gdf: gpd.GeoDataFrame, city: CityData,
                          rebuild: bool = False, synthetic: bool = False) -> dict[str, Path]:
    """Write (and cache) the metro polygon GeoJSON + the folium context map."""
    from . import mapviz

    paths = output_paths(cfg, synthetic=synthetic)
    if rebuild or not paths["map"].exists() or not paths["geojson"].exists():
        mapviz.save_polygon_geojson(gdf, paths["geojson"])
        mapviz.save_map(mapviz.build_context_map(cfg, gdf, city), paths["map"])
    return paths
