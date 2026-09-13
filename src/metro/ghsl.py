"""GHSL reference layers aggregated to H3 — for VALIDATION ONLY.

Nothing here feeds urban eligibility or the metro boundary. The two products
are used to score the final connected footprint against an independent view
of the same cities:

* **GHS-BUILT-S R2023A, epoch 2020, 100 m, Mollweide** — built-up surface in
  m² per pixel (0..10,000). Pixels are summed by centre into H3 cells and
  divided by the cell area to give a built-up FRACTION. This is a
  remote-sensing product (Sentinel-2 / Landsat composites), so it is the more
  independent of the two references.
* **GHS-SMOD R2023A, epoch 2020, 1 km, Mollweide** — the official Degree of
  Urbanisation grid (classes 10..30). The class is sampled at each cell
  centroid. SMOD is derived from GHS-POP and GHS-BUILT, so it shares the
  DEGURBA *concept* with the WorldPop branch of the OR rule even though the
  underlying population surface is a different product.

Both rasters are Mollweide (ESRI:54009). Cell centroids and pixel centres are
transformed explicitly; nothing is resampled.
"""
from __future__ import annotations

import math
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from . import grid
from .config import Config

MOLLWEIDE = "ESRI:54009"
# GHSL 100 m tile scheme: 1000 km squares, origin at the top-left corner
# (-18,041,000 m, 9,000,000 m); row 1 is the northernmost row.
TILE_ORIGIN_X = -18_041_000.0
TILE_ORIGIN_Y = 9_000_000.0
TILE_SIZE = 1_000_000.0


def _vcfg(cfg: Config) -> dict:
    return dict((cfg.get("validation", {}) or {}).get("ghsl", {}) or {})


def cache_dir(cfg: Config) -> Path:
    d = cfg.data_dir / _vcfg(cfg).get("cache_subdir", "ghsl_cache")
    d.mkdir(parents=True, exist_ok=True)
    return d


def _transformer(src_crs, dst_crs):
    from pyproj import Transformer

    return Transformer.from_crs(src_crs, dst_crs, always_xy=True)


def mollweide_bounds(bounds_wgs84, pad_m: float = 1_500.0) -> tuple[float, float, float, float]:
    """Mollweide bounding box that covers a WGS84 bounding box.

    The image of a lon/lat rectangle is curved, so corners alone can miss the
    extreme x of an edge; sampling the edges densely avoids clipping.
    """
    minx, miny, maxx, maxy = bounds_wgs84
    tr = _transformer("EPSG:4326", MOLLWEIDE)
    lons = np.linspace(minx, maxx, 25)
    lats = np.linspace(miny, maxy, 25)
    pts = ([(lo, miny) for lo in lons] + [(lo, maxy) for lo in lons]
           + [(minx, la) for la in lats] + [(maxx, la) for la in lats])
    xs, ys = tr.transform([p[0] for p in pts], [p[1] for p in pts])
    return (min(xs) - pad_m, min(ys) - pad_m, max(xs) + pad_m, max(ys) + pad_m)


def tile_id(x: float, y: float) -> str:
    col = int(math.floor((x - TILE_ORIGIN_X) / TILE_SIZE)) + 1
    row = int(math.floor((TILE_ORIGIN_Y - y) / TILE_SIZE)) + 1
    return f"R{row}_C{col}"


def tiles_for_bounds(bounds_wgs84) -> list[str]:
    x0, y0, x1, y1 = mollweide_bounds(bounds_wgs84)
    tiles = set()
    xs = np.arange(x0, x1 + TILE_SIZE, TILE_SIZE / 2)
    ys = np.arange(y0, y1 + TILE_SIZE, TILE_SIZE / 2)
    for x in np.clip(xs, x0, x1):
        for y in np.clip(ys, y0, y1):
            tiles.add(tile_id(float(x), float(y)))
    return sorted(tiles)


def _download(url: str, dest: Path, progress=None) -> Path:
    import requests

    if dest.exists():
        return dest
    if progress:
        progress(0.1, f"Downloading {dest.name}…")
    tmp = dest.with_suffix(dest.suffix + ".part")
    with requests.get(url, stream=True, timeout=900) as r:
        r.raise_for_status()
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(chunk_size=1 << 20):
                f.write(chunk)
    tmp.replace(dest)
    return dest


def _extract_tif(zip_path: Path, directory: Path) -> Path:
    with zipfile.ZipFile(zip_path) as zf:
        names = [n for n in zf.namelist() if n.lower().endswith(".tif")]
        if not names:
            raise FileNotFoundError(f"no GeoTIFF inside {zip_path.name}")
        target = directory / Path(names[0]).name
        if not target.exists():
            zf.extract(names[0], directory)
            extracted = directory / names[0]
            if extracted != target:
                extracted.replace(target)
        return target


def ensure_built_s_tile(cfg: Config, tile: str, progress=None) -> Path:
    url = _vcfg(cfg)["built_s_tile_url"].format(tile=tile)
    directory = cache_dir(cfg)
    zip_path = _download(url, directory / Path(url).name, progress)
    return _extract_tif(zip_path, directory)


def ensure_smod(cfg: Config, progress=None) -> Path:
    url = _vcfg(cfg)["smod_url"]
    directory = cache_dir(cfg)
    zip_path = _download(url, directory / Path(url).name, progress)
    return _extract_tif(zip_path, directory)


# ----------------------------------------------------------------------
def _read_window(src, bounds_m):
    """Integer-aligned window of a Mollweide raster covering `bounds_m`."""
    from rasterio.windows import Window, from_bounds

    x0, y0, x1, y1 = bounds_m
    want = from_bounds(x0, y0, x1, y1, src.transform)
    left = max(0, int(math.floor(want.col_off)))
    top = max(0, int(math.floor(want.row_off)))
    right = min(src.width, int(math.ceil(want.col_off + want.width)))
    bottom = min(src.height, int(math.ceil(want.row_off + want.height)))
    if right <= left or bottom <= top:
        return None, None
    window = Window(left, top, right - left, bottom - top)
    return src.read(1, window=window), src.window_transform(window)


def builtup_m2_per_cell(cfg: Config, gdf, tile_paths: dict[str, Path] | None = None,
                        progress=None) -> pd.Series:
    """Sum of GHS-BUILT-S built-up m² whose pixel centre falls in each cell."""
    import rasterio

    res = cfg["grid"]["h3_resolution"]
    bounds_m = mollweide_bounds(tuple(gdf.total_bounds))
    tiles = tiles_for_bounds(tuple(gdf.total_bounds))
    to_wgs = _transformer(MOLLWEIDE, "EPSG:4326")
    total = pd.Series(0.0, index=gdf.index)
    for tile in tiles:
        path = (tile_paths or {}).get(tile) or ensure_built_s_tile(cfg, tile, progress)
        with rasterio.open(path) as src:
            arr, t = _read_window(src, bounds_m)
            nodata = src.nodata
        if arr is None:
            continue
        valid = np.isfinite(arr) & (arr > 0)
        if nodata is not None:
            valid &= arr != nodata
        rows, cols = np.nonzero(valid)
        if rows.size == 0:
            continue
        xs = t.c + (cols + 0.5) * t.a
        ys = t.f + (rows + 0.5) * t.e
        lons, lats = to_wgs.transform(xs, ys)
        cells = [grid.latlng_to_cell(la, lo, res) for la, lo in zip(lats, lons)]
        summed = pd.Series(arr[rows, cols].astype("float64")).groupby(pd.Index(cells)).sum()
        total = total.add(summed.reindex(gdf.index).fillna(0.0), fill_value=0.0)
    return total


def builtup_fraction_per_cell(cfg: Config, gdf, **kw) -> pd.Series:
    import h3

    m2 = builtup_m2_per_cell(cfg, gdf, **kw)
    area_m2 = pd.Series([h3.cell_area(c, unit="m^2") for c in gdf.index], index=gdf.index)
    return (m2 / area_m2).clip(upper=1.0)


def smod_class_per_cell(cfg: Config, gdf, smod_path: Path | None = None, progress=None) -> pd.Series:
    """GHS-SMOD Degree of Urbanisation class sampled at each cell centroid."""
    import rasterio

    path = smod_path or ensure_smod(cfg, progress)
    tr = _transformer("EPSG:4326", MOLLWEIDE)
    xs, ys = tr.transform(gdf["lng"].to_numpy(), gdf["lat"].to_numpy())
    with rasterio.open(path) as src:
        vals = np.array([v[0] for v in src.sample(zip(xs, ys))], dtype="float64")
        nodata = src.nodata
    if nodata is not None:
        vals = np.where(vals == nodata, 0, vals)
    vals = np.where(np.isfinite(vals) & (vals > 0), vals, 0)
    return pd.Series(vals.astype(int), index=gdf.index)


def attach_ghsl(cfg: Config, gdf, progress=None):
    """Add `ghs_built_frac` and `ghs_smod` columns (validation layers)."""
    out = gdf.copy()
    out["ghs_built_frac"] = builtup_fraction_per_cell(cfg, out, progress=progress).values
    out["ghs_smod"] = smod_class_per_cell(cfg, out, progress=progress).values
    return out


# ----------------------------------------------------------------------
def area_metrics(pred, ref, area) -> dict:
    """Area-weighted precision / recall / IoU of two boolean cell masks."""
    pred = pred.astype(bool)
    ref = ref.astype(bool)
    inter = float(area[pred & ref].sum())
    p = float(area[pred].sum())
    r_ = float(area[ref].sum())
    union = float(area[pred | ref].sum())
    return {
        "pred_km2": p, "ref_km2": r_, "intersection_km2": inter,
        "precision": inter / p if p else None,
        "recall": inter / r_ if r_ else None,
        "iou": inter / union if union else None,
        "commission_km2": p - inter, "omission_km2": r_ - inter,
    }
