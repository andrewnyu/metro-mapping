"""Road-network travel time from the CBD — the functional layer for the Philippines.

Why roads
---------
Outside Metro Manila there is no rail; commuting is by jeepney, UV express van,
bus and tricycle on the same road network OSM maps. Road travel time to the
downtown is therefore the honest stand-in for commuting integration where no
origin-destination data exist. It is a proxy: free-flow class speeds, no
congestion, no waiting time, no ferry links.

Method
------
1. Build a directed graph from the cached road layer. Feature version 2 layers
   carry OSMnx ``u``/``v``; two-way streets already appear as two directed
   edges, so no reverse edges are added. Legacy layers fall back to rounded
   endpoint coordinates as node ids.
2. Edge minutes = physical length / class speed (``travel_time.speeds_kph``).
3. Dijkstra on the reversed graph from the node nearest the CBD gives the
   inbound time from every node.
4. A cell's time is the minimum over reachable nodes inside it; a cell with no
   node walks to the nearest reachable node (``walk_kph``) unless that is
   further than ``max_walk_km``, in which case it is unreachable (NaN).

The result is cached per grid like the raster layers.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import grid

DEFAULT_SPEEDS_KPH = {
    "motorway": 70, "motorway_link": 50, "trunk": 50, "trunk_link": 40,
    "primary": 40, "primary_link": 35, "secondary": 35, "secondary_link": 30,
    "tertiary": 30, "tertiary_link": 25, "unclassified": 25, "residential": 20,
    "living_street": 15, "service": 15, "road": 25,
}


def _tcfg(cfg) -> dict:
    return dict(cfg.get("travel_time", {}) or {})


def build_graph(roads, metric_crs, speeds: dict | None = None, default_kph: float = 25.0):
    """Directed graph with `minutes` edge weights and `lnglat` node positions."""
    import networkx as nx

    speeds = {**DEFAULT_SPEEDS_KPH, **(speeds or {})}
    G = nx.DiGraph()
    if roads is None or roads.empty:
        return G
    lengths_m = roads.to_crs(metric_crs).geometry.length.to_numpy()
    highways = roads["highway"].astype(str).to_numpy()
    geoms = roads.geometry.values
    has_ids = {"u", "v"} <= set(roads.columns)
    us = roads["u"].to_numpy() if has_ids else None
    vs = roads["v"].to_numpy() if has_ids else None
    for i in range(len(roads)):
        geom = geoms[i]
        if geom is None or geom.is_empty:
            continue
        coords = geom.coords
        a, b = coords[0], coords[-1]
        if has_ids and us[i] >= 0 and vs[i] >= 0:
            u, v = int(us[i]), int(vs[i])
        else:
            u = (round(a[0], 6), round(a[1], 6))
            v = (round(b[0], 6), round(b[1], 6))
        kph = float(speeds.get(highways[i], default_kph))
        minutes = lengths_m[i] / 1000.0 / max(kph, 1.0) * 60.0
        if G.has_edge(u, v):
            if minutes < G[u][v]["minutes"]:
                G[u][v]["minutes"] = minutes
        else:
            G.add_edge(u, v, minutes=minutes)
        G.nodes[u]["lnglat"] = (a[0], a[1])
        G.nodes[v]["lnglat"] = (b[0], b[1])
    return G


def travel_time_per_cell(cfg, gdf, roads, cbd_latlng) -> pd.Series:
    import networkx as nx
    from pyproj import Transformer
    from scipy.spatial import cKDTree

    t = _tcfg(cfg)
    res = cfg["grid"]["h3_resolution"]
    metric_crs = gdf.estimate_utm_crs()
    G = build_graph(roads, metric_crs, t.get("speeds_kph"), float(t.get("default_kph", 25)))
    out = pd.Series(np.nan, index=gdf.index, dtype="float64")
    if G.number_of_nodes() == 0:
        return out

    nodes = list(G.nodes)
    lnglat = np.array([G.nodes[n]["lnglat"] for n in nodes], dtype="float64")
    tr = Transformer.from_crs("EPSG:4326", metric_crs, always_xy=True)
    xs, ys = tr.transform(lnglat[:, 0], lnglat[:, 1])
    xy = np.column_stack([xs, ys])
    cbd_lat, cbd_lng = cbd_latlng
    cx, cy = tr.transform(cbd_lng, cbd_lat)
    tree = cKDTree(xy)
    cbd_node = nodes[int(tree.query([cx, cy])[1])]

    # Inbound: time from every node TO the CBD = forward search on the reversed graph.
    times = nx.single_source_dijkstra_path_length(G.reverse(copy=False), cbd_node, weight="minutes")
    reach = np.array([times.get(n, np.nan) for n in nodes], dtype="float64")
    reachable = np.isfinite(reach)

    # Minimum over reachable nodes inside each cell.
    cells = np.array([grid.latlng_to_cell(la, lo, res) for lo, la in lnglat])
    per_cell = pd.Series(reach[reachable]).groupby(pd.Index(cells[reachable])).min()
    out.loc[out.index.intersection(per_cell.index)] = per_cell.reindex(out.index).dropna()

    # Cells without a reachable node: walk to the nearest reachable node.
    missing = out.index[out.isna()]
    if len(missing) and reachable.any():
        rtree = cKDTree(xy[reachable])
        mx, my = tr.transform(gdf.loc[missing, "lng"].to_numpy(), gdf.loc[missing, "lat"].to_numpy())
        dist, idx = rtree.query(np.column_stack([mx, my]))
        walk_kph = float(t.get("walk_kph", 4.5))
        max_walk_m = float(t.get("max_walk_km", 3.0)) * 1000.0
        walk_min = dist / 1000.0 / walk_kph * 60.0
        base = reach[reachable][idx]
        vals = np.where(dist <= max_walk_m, base + walk_min, np.nan)
        out.loc[missing] = vals
    return out


def attach_travel_time(cfg, gdf, city, *, rebuild: bool = False, progress=None):
    """Add `tt_cbd_min` (minutes by road to the CBD; NaN = unreachable)."""
    from . import rasters
    from .data import layer_paths

    gdf = gdf.copy()
    t = _tcfg(cfg)
    if not t.get("enabled", True) or city.source != "osm":
        gdf["tt_cbd_min"] = np.nan
        gdf.attrs["travel_time_source"] = "disabled" if not t.get("enabled", True) else "synthetic_skipped"
        return gdf
    cbd = gdf.attrs.get("cbd", (float(gdf["lat"].mean()), float(gdf["lng"].mean())))
    settings = {"speeds_kph": t.get("speeds_kph"), "default_kph": t.get("default_kph", 25),
                "walk_kph": t.get("walk_kph", 4.5), "max_walk_km": t.get("max_walk_km", 3.0),
                "cbd": [round(float(cbd[0]), 6), round(float(cbd[1]), 6)]}
    roads_path = layer_paths(cfg)["roads"]

    def build():
        if progress:
            progress(0.5, "Routing travel time to downtown…")
        return gdf.assign(tt_cbd_min=travel_time_per_cell(cfg, gdf, city.roads, cbd).values)

    out = rasters._cached_layer(cfg, gdf, "travel_time", settings, roads_path, ["tt_cbd_min"], build, rebuild)
    out.attrs["travel_time_source"] = "osm_roads_free_flow"
    return out


def reach_summary(cfg, gdf, cutoffs=None) -> dict:
    """Area and population of the extent (and core) within each cutoff."""
    cutoffs = cutoffs or _tcfg(cfg).get("reach_cutoffs_min", [30, 45, 60])
    if "tt_cbd_min" not in gdf.columns or "in_metro" not in gdf.columns:
        return {}
    tt = gdf["tt_cbd_min"]
    area = gdf["cell_area_km2"] if "cell_area_km2" in gdf.columns else None
    pop = gdf["population"] if "population" in gdf.columns else None
    ext = gdf["in_metro"].astype(bool)
    core = gdf["in_metro_core"].astype(bool) if "in_metro_core" in gdf.columns else None
    out = {"source": gdf.attrs.get("travel_time_source"), "cutoffs_min": list(cutoffs),
           "extent_median_min": float(tt[ext].median()) if ext.any() else None,
           "extent_p90_min": float(tt[ext].quantile(0.9)) if ext.any() else None,
           "extent_unreachable_cells": int((ext & tt.isna()).sum()), "reach": {}}
    for c in cutoffs:
        m = ext & (tt <= float(c))
        row = {"cells": int(m.sum())}
        if area is not None:
            row["km2"] = float(area[m].sum())
        if pop is not None:
            row["population"] = round(float(pop[m].sum()))
        if core is not None:
            row["core_cells"] = int((core & (tt <= float(c))).sum())
        out["reach"][str(int(c))] = row
    return out
