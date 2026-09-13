"""Render satellite-backed figures of the delineated footprint for the abstract.

Two study cities are drawn because they bracket the method's behaviour:
Puerto Princesa contracts to 1.3% of its administrative area, Dumaguete
expands to 119.4% of its own. Each figure pairs the chartered-city boundary
with the delineated footprint over the same Esri World Imagery basemap, so a
reader can see that the contraction and the expansion both follow visible
built-up land rather than a jurisdiction line.

Imagery is fetched from the keyless Esri World Imagery tile service and cached
under ``data/raster_cache/esri_tiles``; nothing here feeds the delineation.
"""
from __future__ import annotations

import json
import math
import urllib.request
from pathlib import Path

import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from PIL import Image
from shapely.geometry import box

ROOT = Path(__file__).resolve().parents[1]
WEBAPP_DATA = ROOT / "data" if False else ROOT / "webapp" / "data"
TILE_CACHE = ROOT / "data" / "raster_cache" / "esri_tiles"
OUT_DIR = ROOT / "output" / "figures"

TILE_URL = (
    "https://server.arcgisonline.com/ArcGIS/rest/services/"
    "World_Imagery/MapServer/tile/{z}/{y}/{x}"
)
ATTRIBUTION = "Imagery: Esri World Imagery (Maxar, Earthstar Geographics)"
USER_AGENT = "metro-mapping/0.1 (research figure builder)"

# Evidence palette. Kept colour-blind safe and legible over dark imagery.
C_OSM = "#f2c14e"      # OSM establishment/road evidence only
C_POP = "#4fa3d9"      # WorldPop urban centre only
C_BOTH = "#e2543a"     # both lines of evidence
C_CONN = "#9b8ec4"     # flagged land connector
C_METRO = "#ff2d55"    # delineated metro outline
C_ADMIN = "#00e5c0"    # administrative boundary
C_CBD = "#ffffff"


# --------------------------------------------------------------------------
# Web Mercator tile handling
# --------------------------------------------------------------------------
def _deg2num(lon: float, lat: float, z: int) -> tuple[float, float]:
    n = 2.0 ** z
    x = (lon + 180.0) / 360.0 * n
    rad = math.radians(lat)
    y = (1.0 - math.asinh(math.tan(rad)) / math.pi) / 2.0 * n
    return x, y


def _fetch_tile(z: int, x: int, y: int) -> Image.Image:
    path = TILE_CACHE / str(z) / str(x) / f"{y}.jpg"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(
            TILE_URL.format(z=z, x=x, y=y), headers={"User-Agent": USER_AGENT}
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            path.write_bytes(resp.read())
    return Image.open(path).convert("RGB")


def basemap(bounds: tuple[float, float, float, float], zoom: int):
    """Mosaic imagery covering ``bounds`` (lon/lat). Returns image + extent."""
    west, south, east, north = bounds
    x0f, y0f = _deg2num(west, north, zoom)
    x1f, y1f = _deg2num(east, south, zoom)
    x0, x1 = int(math.floor(x0f)), int(math.floor(x1f))
    y0, y1 = int(math.floor(y0f)), int(math.floor(y1f))
    cols, rows = x1 - x0 + 1, y1 - y0 + 1
    mosaic = Image.new("RGB", (cols * 256, rows * 256))
    for xi in range(x0, x1 + 1):
        for yi in range(y0, y1 + 1):
            mosaic.paste(_fetch_tile(zoom, xi, yi), ((xi - x0) * 256, (yi - y0) * 256))
    # Extent of the mosaic in lon/lat, so overlays in EPSG:4326 line up.
    n = 2.0 ** zoom

    def _num2lat(yt: float) -> float:
        return math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * yt / n))))

    ext = (
        x0 / n * 360.0 - 180.0,
        (x1 + 1) / n * 360.0 - 180.0,
        _num2lat(y1 + 1),
        _num2lat(y0),
    )
    return mosaic, ext


def pick_zoom(bounds, target_px: int = 1900, cap: int = 16) -> int:
    """Smallest zoom whose mosaic is at least ``target_px`` wide."""
    west, _, east, _ = bounds
    for z in range(6, cap + 1):
        if (east - west) / 360.0 * (2 ** z) * 256 >= target_px:
            return z
    return cap


# --------------------------------------------------------------------------
# Data loading
# --------------------------------------------------------------------------
def load_city(slug: str, boundary_file: str):
    cells = gpd.read_file(WEBAPP_DATA / f"{slug}_cells.geojson").set_crs(4326)
    metro = gpd.read_file(WEBAPP_DATA / f"{slug}_metro.geojson").set_crs(4326)
    admin = gpd.read_parquet(
        ROOT / "data" / "osm_cache" / f"{boundary_file}.parquet"
    ).to_crs(4326)
    meta = json.loads((WEBAPP_DATA / f"{slug}_metro.geojson").read_text())
    return cells, metro, admin, meta["features"][0]["properties"]


def evidence_class(cells: gpd.GeoDataFrame) -> gpd.GeoSeries:
    ou = cells["ou"].fillna(0).astype(int)
    uc = cells.get("uc", 0)
    uc = (uc.fillna(0).astype(int) if hasattr(uc, "fillna") else np.zeros(len(cells), int))
    cn = cells.get("cn", 0)
    cn = (cn.fillna(0).astype(int) if hasattr(cn, "fillna") else np.zeros(len(cells), int))
    out = np.full(len(cells), "none", dtype=object)
    out[(ou == 1) & (uc == 0)] = "osm"
    out[(ou == 0) & (uc == 1)] = "pop"
    out[(ou == 1) & (uc == 1)] = "both"
    out[cn == 1] = "conn"
    return out


# --------------------------------------------------------------------------
# Drawing
# --------------------------------------------------------------------------
def pad(bounds, frac=0.06):
    w, s, e, n = bounds
    dx, dy = (e - w) * frac, (n - s) * frac
    return (w - dx, s - dy, e + dx, n + dy)


def square(bounds, aspect=1.0):
    """Expand bounds so the panel is not distorted at the target aspect."""
    w, s, e, n = bounds
    cx, cy = (w + e) / 2, (s + n) / 2
    lat_scale = math.cos(math.radians(cy))
    half_w, half_h = (e - w) / 2, (n - s) / 2
    if half_w * lat_scale < half_h * aspect:
        half_w = half_h * aspect / lat_scale
    else:
        half_h = half_w * lat_scale / aspect
    return (cx - half_w, cy - half_h, cx + half_w, cy + half_h)


def draw_panel(ax, view, cells, metro, admin, *, show_cells: bool, title: str,
               cbd=None, zoom_cap=16, scalebar_km=None):
    view = square(view)
    img, ext = basemap(view, pick_zoom(view, cap=zoom_cap))
    ax.imshow(np.asarray(img), extent=[ext[0], ext[1], ext[2], ext[3]],
              origin="upper", interpolation="bilinear", zorder=0)

    admin.boundary.plot(ax=ax, color=C_ADMIN, linewidth=1.5, zorder=3)

    if show_cells:
        klass = evidence_class(cells)
        sel = cells["mt"].fillna(0).astype(int) == 1
        for key, colour in (("osm", C_OSM), ("pop", C_POP),
                            ("both", C_BOTH), ("conn", C_CONN)):
            sub = cells[sel & (klass == key)]
            if len(sub):
                sub.plot(ax=ax, facecolor=colour, alpha=0.45,
                         edgecolor=colour, linewidth=0.3, zorder=4)

    metro.boundary.plot(ax=ax, color=C_METRO, linewidth=2.0, zorder=6)

    if cbd is not None:
        ax.plot(*cbd, marker="*", markersize=19, color=C_CBD,
                markeredgecolor="#111111", markeredgewidth=0.8, zorder=8)

    ax.set_xlim(view[0], view[2])
    ax.set_ylim(view[1], view[3])
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_edgecolor("#3a3a3a")
        spine.set_linewidth(0.8)
    ax.set_title(title, fontsize=9.0, color="#1a1a1a", pad=5, linespacing=1.35)

    if scalebar_km:
        _scalebar(ax, view, scalebar_km)
    return view


def _scalebar(ax, view, km):
    w, s, e, n = view
    lat = (s + n) / 2
    deg = km / (111.320 * math.cos(math.radians(lat)))
    x0 = w + (e - w) * 0.06
    y0 = s + (n - s) * 0.06
    ax.plot([x0, x0 + deg], [y0, y0], color="white", linewidth=3.2,
            solid_capstyle="butt", zorder=9)
    ax.text(x0 + deg / 2, y0 + (n - s) * 0.018, f"{km} km", ha="center",
            va="bottom", fontsize=8.6, color="white", zorder=9)


def build(slug, boundary_file, subtitle_a, subtitle_b, *,
          context_from="admin", scalebars=(20, 5)):
    cells, metro, admin, props = load_city(slug, boundary_file)
    cbd = None
    feat = ROOT / "data" / f"{boundary_file.replace('_boundary','')}_features_res8_12km.parquet"
    if feat.exists():
        f = gpd.read_parquet(feat) if feat.suffix == ".parquet" else None
        try:
            import pandas as pd
            f = pd.read_parquet(feat)
            cbd = (float(f["cbd_lng"].iloc[0]), float(f["cbd_lat"].iloc[0]))
        except Exception:
            cbd = None

    fig, axes = plt.subplots(1, 2, figsize=(7.4, 4.45), dpi=300)
    fig.patch.set_facecolor("white")

    ctx = admin.total_bounds if context_from == "admin" else metro.total_bounds
    ctx = pad(tuple(ctx), 0.05)
    draw_panel(axes[0], ctx, cells, metro, admin, show_cells=False,
               title=subtitle_a, zoom_cap=13, scalebar_km=scalebars[0])

    det = pad(tuple(metro.total_bounds), 0.16)
    draw_panel(axes[1], det, cells, metro, admin, show_cells=True,
               title=subtitle_b, cbd=cbd, zoom_cap=15, scalebar_km=scalebars[1])

    handles = [
        Line2D([], [], color=C_ADMIN, lw=1.6, label="Administrative boundary"),
        Line2D([], [], color=C_METRO, lw=2.0, label="Delineated metro footprint"),
        Patch(facecolor=C_OSM, alpha=0.6, label="OSM evidence only"),
        Patch(facecolor=C_POP, alpha=0.6, label="Population centre only"),
        Patch(facecolor=C_BOTH, alpha=0.6, label="Both"),
        Line2D([], [], color=C_CBD, marker="*", lw=0, markersize=9,
               markeredgecolor="#111", label="Detected CBD seed"),
    ]
    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False,
               fontsize=7.8, bbox_to_anchor=(0.5, 0.028), columnspacing=2.2,
               labelspacing=0.5, handlelength=1.5, handletextpad=0.5)
    fig.text(0.5, 0.012, ATTRIBUTION, ha="center", va="bottom",
             fontsize=6.8, color="#888888")
    fig.tight_layout(rect=(0.005, 0.155, 0.995, 0.925))

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / f"{slug}_satellite_overlay.png"
    fig.savefig(out, dpi=300, facecolor="white")
    plt.close(fig)
    print("wrote", out, f"({props['area_km2']} km2, {props['cells']} cells)")
    return out


def _city_numbers(slug: str) -> dict:
    """Panel titles read the current export, never typed numbers."""
    manifest = json.loads((WEBAPP_DATA / "manifest.json").read_text())
    city = next(c for c in manifest["cities"] if c["slug"] == slug)
    return {
        "metro": city["metro_km2"],
        "land": city.get("admin_land_km2"),
        "outside": city.get("metro_outside_admin_km2"),
        "ratio": city.get("metro_admin_ratio_pct"),
    }


def main():
    pp = _city_numbers("puerto_princesa_city")
    build(
        "puerto_princesa_city", "puerto_princesa_city_r9481097_boundary",
        f"(a) Declared land {pp['land']:,.0f} km$^2$, mostly forest,\n"
        f"with the {pp['metro']:,.1f} km$^2$ footprint ({pp['ratio']:.1f}%) outlined",
        "(b) Detail: selected cells shaded by the evidence\nthat qualified them",
        scalebars=(20, 5),
    )
    du = _city_numbers("dumaguete_city")
    build(
        "dumaguete_city", "dumaguete_city_boundary",
        f"(a) Declared land {du['land']:,.1f} km$^2$ ends mid-conurbation;\n"
        f"the {du['metro']:,.1f} km$^2$ footprint puts {du['outside']:,.0f} km$^2$ past the line",
        "(b) Detail: selected cells shaded by the evidence\nthat qualified them",
        context_from="metro", scalebars=(5, 5),
    )


if __name__ == "__main__":
    main()
