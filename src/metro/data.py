"""Data loading: OpenStreetMap boundary, roads and POIs for a city.

Strategy
--------
1. Geocode the city, buffer it to a study region (a metro spills past the
   city line, so we analyse a buffered area).
2. Pull POIs and the drivable road network from OSM via OSMnx.
3. Cache everything to ``data/osm_cache`` as GeoParquet so re-runs are fast
   and reproducible offline.
4. If OSM is unreachable (no network) we fall back to a *synthetic* city so
   the rest of the pipeline + the web app still run end to end.

Everything downstream consumes the plain GeoDataFrames returned here, so a
real cadastral / PSA dataset can be swapped in later without touching the
feature or model code.
"""
from __future__ import annotations

import warnings
from dataclasses import dataclass
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import requests
from shapely.geometry import LineString, Point, Polygon

from .config import Config, normalise_osm_id, fallback_osm_id

WGS84 = "EPSG:4326"


@dataclass
class CityData:
    """Bundle of everything the feature stage needs."""

    boundary: gpd.GeoDataFrame      # official city polygon(s)
    study_region: Polygon           # buffered analysis area (WGS84)
    pois: gpd.GeoDataFrame          # one row per OSM element: osm_element, category, weight, geometry(Point)
    roads: gpd.GeoDataFrame         # drivable directed edges: u, v, key, osmid, oneway, highway
    major_roads: gpd.GeoDataFrame   # subset: arterials only
    water: gpd.GeoDataFrame         # inland water polygons (lakes/rivers/bays)
    source: str                     # 'osm' or 'synthetic'
    source_error: str | None = None # failure that caused synthetic fallback

    @property
    def center(self) -> tuple[float, float]:
        c = self.study_region.centroid
        return (c.y, c.x)  # (lat, lng)


ProgressFn = "Callable[[float, str], None] | None"


def _p(progress, frac: float, msg: str) -> None:
    """Report progress if a callback was provided (no-op otherwise)."""
    if progress is not None:
        progress(frac, msg)


# ======================================================================
# Public entry point
# ======================================================================
def load_city_data(cfg: Config, use_cache: bool = True, force_synthetic: bool = False,
                   progress: ProgressFn = None) -> CityData:
    if force_synthetic:
        _p(progress, 0.4, "Generating synthetic city…")
        return _synthetic_city(cfg)
    if not cfg["city"].get("osm_id"):
        cfg["city"]["osm_id"] = fallback_osm_id(cfg, cfg["city"]["place"])
    try:
        return _load_from_osm(cfg, use_cache=use_cache, progress=progress)
    except Exception as exc:  # network down, geocode miss, etc.
        source_error = f"{type(exc).__name__}: {exc}"
        warnings.warn(
            f"OSM load failed ({source_error}). "
            "Falling back to a SYNTHETIC city so the app still runs.",
            stacklevel=2,
        )
        _p(progress, 0.4, "OSM unavailable — using synthetic city…")
        city = _synthetic_city(cfg)
        city.source_error = source_error
        return city


# ======================================================================
# OSM path
# ======================================================================
def _load_from_osm(cfg: Config, use_cache: bool, progress: ProgressFn = None) -> CityData:
    import osmnx as ox

    ox.settings.use_cache = True
    ox.settings.cache_folder = str(cfg.cache_dir / "osmnx")
    ox.settings.log_console = False
    ox.settings.http_user_agent = cfg.get("osm", {}).get(
        "http_user_agent", "Metro-Mapping/0.1 (+https://github.com/andrewnyu/metro-mapping)")
    ox.settings.requests_timeout = int(cfg.get("osm", {}).get("requests_timeout", 45))
    ox.settings.overpass_rate_limit = bool(cfg.get("osm", {}).get("overpass_rate_limit", False))
    ox.settings.overpass_url = _overpass_urls(cfg)[0]

    buf = cfg["city"]["study_buffer_km"]
    paths = layer_paths(cfg)
    f_bound, f_pois, f_roads, f_water = (
        paths["boundary"], paths["pois"], paths["roads"], paths["water"])

    cached = all(f.exists() for f in (f_bound, f_pois, f_roads, f_water))
    if use_cache and cached:
        try:
            boundary = _coerce_city_boundary(gpd.read_parquet(f_bound), cfg)
        except LookupError:
            cached = False
    if use_cache and cached:
        _p(progress, 0.6, "Loading cached city layers…")
        pois = gpd.read_parquet(f_pois)
        roads = gpd.read_parquet(f_roads)
        water = gpd.read_parquet(f_water)
        study = _buffer_region(boundary, buf)
    else:
        _p(progress, 0.05, f"Geocoding {cfg['city']['place']}…")
        boundary = _geocode_boundary(ox, cfg).to_crs(WGS84)
        study = _buffer_region(boundary, buf)
        pois, roads, water = _fetch_osm_layers_with_fallbacks(ox, study, cfg, progress)
        _p(progress, 0.75, "Caching city layers to disk…")
        boundary.to_parquet(f_bound)
        pois.to_parquet(f_pois)
        roads.to_parquet(f_roads)
        water.to_parquet(f_water)

    major = roads[roads["is_major"]].copy()
    return CityData(boundary, study, pois, roads, major, water, source="osm")


def layer_paths(cfg: Config) -> dict[str, Path]:
    """Cached OSM layer files for the configured city (may not exist yet)."""
    slug = cfg.city_cache_slug()
    buf = cfg["city"]["study_buffer_km"]
    cache = cfg.cache_dir
    return {
        "boundary": cache / f"{slug}_boundary.parquet",
        "pois": cache / f"{slug}_pois_{buf:g}km.parquet",
        "roads": cache / f"{slug}_roads_{buf:g}km.parquet",
        "water": cache / f"{slug}_water_{buf:g}km.parquet",
    }


def _overpass_urls(cfg: Config) -> list[str]:
    urls = cfg.get("osm", {}).get("overpass_urls") or ["https://overpass-api.de/api"]
    return [str(u).rstrip("/") for u in urls]


def _fetch_osm_layers_with_fallbacks(ox, study: Polygon, cfg: Config, progress: ProgressFn = None):
    errors = []
    urls = _overpass_urls(cfg)
    for i, url in enumerate(urls):
        ox.settings.overpass_url = url
        suffix = "" if i == 0 else f" via fallback {i + 1}/{len(urls)}"
        try:
            _p(progress, 0.15, f"Downloading points of interest{suffix}…")
            pois = _fetch_pois(ox, study, cfg)
            _p(progress, 0.40, f"Downloading road network (largest layer){suffix}…")
            roads = _fetch_roads(ox, study, cfg)
            _p(progress, 0.68, f"Downloading water bodies{suffix}…")
            water = _fetch_water(ox, study, cfg)
            return pois, roads, water
        except Exception as exc:
            errors.append(f"{url}: {type(exc).__name__}: {exc}")
            warnings.warn(
                f"Overpass endpoint failed ({url}): {type(exc).__name__}: {exc}",
                stacklevel=2,
            )
    raise ConnectionError("All Overpass endpoints failed. " + " | ".join(errors))


def _geocode_boundary(ox, cfg: Config) -> gpd.GeoDataFrame:
    """Resolve the city boundary by exact OSM ID, then text search fallback."""
    place = cfg["city"]["place"]
    osm_id = cfg["city"].get("osm_id")
    errors = []
    if osm_id:
        try:
            return _coerce_city_boundary(
                ox.geocode_to_gdf(normalise_osm_id(osm_id), by_osmid=True),
                cfg,
            )
        except Exception as osmid_exc:
            errors.append(f"OSM ID {osm_id!r}: {type(osmid_exc).__name__}: {osmid_exc}")
            warnings.warn(
                f"Exact OSM ID lookup failed for {osm_id!r} "
                f"({type(osmid_exc).__name__}: {osmid_exc}). "
                f"Trying place search for {place!r}.",
                stacklevel=2,
            )
    for which in [None, 1, 2, 3, 4, 5]:
        try:
            kwargs = {} if which is None else {"which_result": which}
            return _coerce_city_boundary(ox.geocode_to_gdf(place, **kwargs), cfg)
        except Exception as exc:
            label = "default" if which is None else f"result {which}"
            errors.append(f"{label}: {type(exc).__name__}: {exc}")
    raise LookupError(f"No administrative city boundary found for {place!r}. " + " | ".join(errors))


def _reject_out_of_country(gdf: gpd.GeoDataFrame, cfg: Config) -> None:
    """Reject a geocode whose centroid lands outside the configured country box.

    Ambiguous PH city names can resolve abroad — "San Carlos City, Negros
    Occidental, Philippines" returns San Carlos, Cojedes, VENEZUELA. Without
    this guard the pipeline happily analyses the wrong continent.
    """
    box = cfg.get("city", {}).get("country_bbox")
    if not box:
        return
    min_lng, min_lat, max_lng, max_lat = (float(v) for v in box)
    c = gdf.geometry.iloc[0].centroid
    if not (min_lng <= c.x <= max_lng and min_lat <= c.y <= max_lat):
        name = str(gdf["display_name"].iloc[0]) if "display_name" in gdf.columns else "result"
        raise LookupError(
            f"geocode landed at ({c.x:.3f}, {c.y:.3f}) — outside the configured "
            f"country bounds {box}: {name}"
        )


def _coerce_city_boundary(gdf: gpd.GeoDataFrame, cfg: Config) -> gpd.GeoDataFrame:
    """Accept admin boundaries or city points; reject schools/airports/malls."""
    gdf = gdf.to_crs(WGS84)
    if gdf.empty:
        raise LookupError("geocode returned no rows")
    _reject_out_of_country(gdf, cfg)
    geom_type = gdf.geometry.iloc[0].geom_type
    cls = str(gdf["class"].iloc[0]) if "class" in gdf.columns else ""
    typ = str(gdf["type"].iloc[0]) if "type" in gdf.columns else ""
    if ("boundary_source" in gdf and gdf["boundary_source"].iloc[0] == "point_buffer"
            and geom_type in {"Polygon", "MultiPolygon"}
            and cls in {"boundary", "place"} and typ in {"administrative", "city", "town"}):
        return gdf
    address_type = str(gdf["addresstype"].iloc[0]) if "addresstype" in gdf.columns else ""
    if address_type in {"city_district", "suburb", "neighbourhood", "quarter", "village"}:
        raise LookupError(f"geocode matched a {address_type}, not a city boundary")
    if cls == "boundary" and typ == "administrative" and geom_type in {"Polygon", "MultiPolygon"}:
        return gdf
    if geom_type == "Point" and cls in {"boundary", "place"} and typ in {"administrative", "city", "town"}:
        return _point_boundary(gdf, cfg)
    name = str(gdf["display_name"].iloc[0]) if "display_name" in gdf.columns else "result"
    raise LookupError(f"geocode matched {cls}/{typ} ({name}), not a city boundary")


def _point_boundary(gdf: gpd.GeoDataFrame, cfg: Config) -> gpd.GeoDataFrame:
    """Create a small boundary around a geocoded city point when OSM lacks one."""
    radius_km = float(cfg.get("osm", {}).get("point_boundary_km", 8.0))
    metric = gdf.to_crs(gdf.estimate_utm_crs())
    out = metric.copy()
    out["geometry"] = metric.geometry.buffer(radius_km * 1000.0)
    out["boundary_source"] = "point_buffer"
    return out.to_crs(WGS84)

def _buffer_region(boundary: gpd.GeoDataFrame, buffer_km: float) -> Polygon:
    """Union + buffer the boundary by buffer_km, returned in WGS84."""
    metric = boundary.to_crs(boundary.estimate_utm_crs())
    buffered = metric.geometry.union_all().buffer(buffer_km * 1000.0)
    return gpd.GeoSeries([buffered], crs=metric.crs).to_crs(WGS84).iloc[0]


def _fetch_pois(ox, study: Polygon, cfg: Config) -> gpd.GeoDataFrame:
    try:
        gdf = ox.features_from_polygon(study, _combined_poi_tags(cfg))
        return _pois_from_osm_features(gdf, cfg)
    except (requests.exceptions.ConnectionError, requests.exceptions.Timeout):
        # Try another endpoint instead of spending eight more network timeouts
        # here. Query/processing failures still use the category fallback.
        raise
    except Exception as combined_exc:
        warnings.warn(
            f"Combined POI fetch failed ({type(combined_exc).__name__}: {combined_exc}); "
            "falling back to category-by-category fetch.",
            stacklevel=2,
        )
        return _fetch_pois_by_category(ox, study, cfg, first_failure=combined_exc)


def _combined_poi_tags(cfg: Config) -> dict:
    tags: dict = {}
    for spec in cfg["poi_categories"].values():
        for key, wanted in spec["tags"].items():
            if wanted is True:
                tags[key] = True
                continue
            if tags.get(key) is True:
                continue
            values = wanted if isinstance(wanted, list) else [wanted]
            tags.setdefault(key, [])
            for value in values:
                if value not in tags[key]:
                    tags[key].append(value)
    return tags


POI_COLUMNS = ["osm_element", "category", "categories", "weight", "lng", "lat"]


def _empty_pois() -> gpd.GeoDataFrame:
    return gpd.GeoDataFrame({c: [] for c in POI_COLUMNS}, geometry=[], crs=WGS84)


def _element_id(index_value) -> str:
    """Stable OSM element identity from an OSMnx features index (type, id)."""
    if isinstance(index_value, tuple) and len(index_value) == 2:
        return f"{index_value[0]}{index_value[1]}"
    return str(index_value)


def _pois_from_osm_features(gdf: gpd.GeoDataFrame, cfg: Config,
                            categories: dict | None = None) -> gpd.GeoDataFrame:
    """Classify raw OSM features into one row per element.

    An element that matches several categories is counted ONCE. Its primary
    ``category`` is the highest-weight match (ties: config order) and every
    match is retained in ``categories`` for inspection. Counting category rows
    instead would let one mall-with-a-bank count as two establishments.
    """
    categories = categories or cfg["poi_categories"]
    if gdf.empty:
        return _empty_pois()
    gdf = gdf.to_crs(WGS84)
    rows = []
    for idx, row in gdf.iterrows():
        if row.geometry is None or row.geometry.is_empty:
            continue
        matches = [
            (category, float(spec["weight"]))
            for category, spec in categories.items()
            if _feature_matches_tags(row, spec["tags"])
        ]
        if not matches:
            continue
        pt = row.geometry.representative_point()
        rows.append({
            "osm_element": _element_id(idx),
            "matches": matches, "lng": pt.x, "lat": pt.y,
        })
    return _collapse_to_elements(rows)


def _collapse_to_elements(rows: list[dict]) -> gpd.GeoDataFrame:
    """Merge category matches per OSM element and pick the primary category."""
    if not rows:
        return _empty_pois()
    merged: dict[str, dict] = {}
    for row in rows:
        entry = merged.setdefault(row["osm_element"], {
            "osm_element": row["osm_element"], "lng": row["lng"], "lat": row["lat"],
            "matches": [],
        })
        for match in row["matches"]:
            if match not in entry["matches"]:
                entry["matches"].append(match)
    out = []
    for entry in merged.values():
        primary = max(entry["matches"], key=lambda m: m[1])  # first max wins ties
        out.append({
            "osm_element": entry["osm_element"],
            "category": primary[0],
            "categories": "|".join(m[0] for m in entry["matches"]),
            "weight": primary[1],
            "lng": entry["lng"], "lat": entry["lat"],
        })
    frame = pd.DataFrame(out)
    return gpd.GeoDataFrame(
        frame[POI_COLUMNS], geometry=gpd.points_from_xy(frame["lng"], frame["lat"]), crs=WGS84
    )


def _feature_matches_tags(row: pd.Series, tags: dict) -> bool:
    return any(_tag_matches(row.get(key), wanted) for key, wanted in tags.items())


def _tag_matches(value, wanted) -> bool:
    if value is None:
        return False
    try:
        if pd.isna(value):
            return False
    except (TypeError, ValueError):
        pass
    if wanted is True:
        return True
    wanted_values = wanted if isinstance(wanted, list) else [wanted]
    actual_values = value if isinstance(value, list) else [value]
    return any(str(actual) == str(w) for actual in actual_values for w in wanted_values)


def _fetch_pois_by_category(
    ox, study: Polygon, cfg: Config, first_failure: Exception | None = None
) -> gpd.GeoDataFrame:
    frames = []
    failures = []
    for category, spec in cfg["poi_categories"].items():
        tags = dict(spec["tags"])
        try:
            gdf = ox.features_from_polygon(study, tags)
        except Exception as exc:
            failures.append(exc)
            continue
        if gdf.empty:
            continue
        # Classify against this category only; elements matched by several
        # category requests are merged by OSM identity below.
        frames.append(_pois_from_osm_features(gdf, cfg, categories={category: spec}))
    if len(failures) == len(cfg["poi_categories"]):
        raise failures[-1]
    frames = [f for f in frames if not f.empty]
    if not frames:
        return _empty_pois()
    rows = []
    for frame in frames:
        for _, r in frame.iterrows():
            rows.append({
                "osm_element": r["osm_element"], "lng": r["lng"], "lat": r["lat"],
                "matches": [(r["category"], float(r["weight"]))],
            })
    return _collapse_to_elements(rows)


ROAD_COLUMNS = ["u", "v", "key", "osmid", "oneway", "highway", "is_major", "geometry"]


def _fetch_roads(ox, study: Polygon, cfg: Config) -> gpd.GeoDataFrame:
    """Directed drivable edges with their OSM identity preserved.

    OSMnx emits one edge per direction, so a two-way street appears twice with
    reversed geometry. The layer keeps every directed edge (``u``, ``v``,
    ``key``, ``osmid``, ``oneway``) so that ``features.physical_roads`` can
    collapse reciprocal pairs into physical segments without guessing.
    ``retain_all`` keeps islands and other disconnected road components; the
    delineation stage decides connectivity on the H3 lattice, not the graph.
    """
    retain_all = bool(cfg["roads"].get("retain_all_components", True))
    G = ox.graph_from_polygon(study, network_type="drive", simplify=True,
                              retain_all=retain_all)
    edges = ox.graph_to_gdfs(G, nodes=False).reset_index().to_crs(WGS84)
    edges["highway"] = edges["highway"].apply(_first_tag)
    major_classes = set(cfg["roads"]["major_classes"])
    edges["is_major"] = edges["highway"].isin(major_classes)
    edges["osmid"] = edges["osmid"].apply(_osmid_key) if "osmid" in edges else ""
    edges["oneway"] = edges["oneway"].apply(_as_bool) if "oneway" in edges else False
    for col in ("u", "v", "key"):
        if col not in edges:
            edges[col] = -1
    return edges[ROAD_COLUMNS].copy()


def _osmid_key(v) -> str:
    if isinstance(v, (list, tuple, set)):
        return ";".join(str(x) for x in sorted(v, key=str))
    return str(v)


def _as_bool(v) -> bool:
    if isinstance(v, (list, tuple, set)):
        return any(_as_bool(x) for x in v)
    if isinstance(v, str):
        return v.strip().lower() in {"yes", "true", "1", "-1", "reversible"}
    try:
        return bool(v) and not pd.isna(v)
    except (TypeError, ValueError):
        return bool(v)


def _fetch_water(ox, study: Polygon, cfg: Config) -> gpd.GeoDataFrame:
    """Inland water polygons (lakes, rivers-as-area, reservoirs, named bays).

    The open ocean is NOT a polygon in OSM, so this only catches mapped water;
    the sea is removed downstream by the reachability rule in features.py.
    """
    tags = {k: v for k, v in cfg["water"]["tags"].items()}
    try:
        gdf = ox.features_from_polygon(study, tags)
    except Exception:
        return gpd.GeoDataFrame({"kind": []}, geometry=[], crs=WGS84)
    if gdf.empty:
        return gpd.GeoDataFrame({"kind": []}, geometry=[], crs=WGS84)
    gdf = gdf.to_crs(WGS84)
    # Keep only (multi)polygon water; drop water tagged on points/lines.
    gdf = gdf[gdf.geometry.geom_type.isin(["Polygon", "MultiPolygon"])]
    return gpd.GeoDataFrame({"kind": ["water"] * len(gdf)}, geometry=gdf.geometry.values, crs=WGS84)


def _first_tag(v):
    return v[0] if isinstance(v, list) else v


# ======================================================================
# Synthetic fallback (offline / demo)
# ======================================================================
def _synthetic_city(cfg: Config, seed: int = 7) -> CityData:
    """A radial mono-centric city: dense core, arterials fanning out."""
    rng = np.random.default_rng(seed)
    # Default centre: Cebu City. Used only for plausible coordinates.
    clat, clng = 10.3157, 123.8854
    deg = 1.0 / 111.0  # ~km per degree

    radius_km = 8.0
    region = Point(clng, clat).buffer(radius_km * deg)
    boundary = gpd.GeoDataFrame(
        {"name": [cfg["city"]["place"]]},
        geometry=[Point(clng, clat).buffer(radius_km * 0.6 * deg)],
        crs=WGS84,
    )
    study = region

    # Radial arterials + a couple of ring roads.
    roads_geom, is_major = [], []
    for ang in np.linspace(0, 2 * np.pi, 8, endpoint=False):
        end = (clng + np.cos(ang) * radius_km * deg, clat + np.sin(ang) * radius_km * deg)
        roads_geom.append(LineString([(clng, clat), end]))
        is_major.append(True)
    for r in (2.5, 5.0):
        ring = Point(clng, clat).buffer(r * deg).exterior
        roads_geom.append(LineString(ring.coords))
        is_major.append(r == 5.0)
    # Minor local streets (random chords) to give road-density texture.
    for _ in range(120):
        a = rng.uniform(0, 2 * np.pi)
        rr = rng.uniform(0.3, radius_km) * deg
        p0 = (clng + np.cos(a) * rr, clat + np.sin(a) * rr)
        p1 = (p0[0] + rng.normal(0, 0.6) * deg, p0[1] + rng.normal(0, 0.6) * deg)
        roads_geom.append(LineString([p0, p1]))
        is_major.append(False)
    roads = gpd.GeoDataFrame(
        {"u": list(range(len(roads_geom))), "v": list(range(1, len(roads_geom) + 1)),
         "key": 0, "osmid": [f"syn{i}" for i in range(len(roads_geom))], "oneway": True,
         "highway": ["primary" if m else "residential" for m in is_major],
         "is_major": is_major},
        geometry=roads_geom, crs=WGS84,
    )

    # A bay biting into the SE so water exclusion has something to remove.
    bay = Point(clng + 4.0 * deg, clat - 4.0 * deg).buffer(3.0 * deg)
    water = gpd.GeoDataFrame({"kind": ["bay"]}, geometry=[bay], crs=WGS84)
    region = region.difference(bay)
    study = region

    # POIs: gaussian cluster at the core + a few satellite sub-centres.
    centers = [(clat, clng, 1.5)] + [
        (clat + rng.normal(0, 3.5) * deg, clng + rng.normal(0, 3.5) * deg, 0.8)
        for _ in range(4)
    ]
    rows = []
    for category, spec in cfg["poi_categories"].items():
        n = rng.integers(20, 60)
        for _ in range(int(n)):
            clat0, clng0, spread = centers[rng.integers(0, len(centers))]
            plat = clat0 + rng.normal(0, spread) * deg
            plng = clng0 + rng.normal(0, spread) * deg
            if not region.contains(Point(plng, plat)):
                continue
            rows.append((category, float(spec["weight"]), plng, plat))
    pois = gpd.GeoDataFrame(
        {"osm_element": [f"synthetic{i}" for i in range(len(rows))],
         "category": [r[0] for r in rows], "categories": [r[0] for r in rows],
         "weight": [r[1] for r in rows],
         "lng": [r[2] for r in rows], "lat": [r[3] for r in rows]},
        geometry=[Point(r[2], r[3]) for r in rows], crs=WGS84,
    )

    major = roads[roads["is_major"]].copy()
    return CityData(boundary, study, pois, roads, major, water, source="synthetic")
