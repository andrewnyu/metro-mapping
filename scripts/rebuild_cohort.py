#!/usr/bin/env python3
"""Rebuild OSM layers, features and raster aggregates for the frozen cohort.

Sequential, logs per-city timing and the SHA-256 of every cached layer file so
the rerun's inputs are recorded. Night lights are skipped (diagnostic only).

    python scripts/rebuild_cohort.py --output-json output/rerun_v2/rebuild_log.json
    python scripts/rebuild_cohort.py --places "Cebu City" --no-rebuild   # features only
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import warnings
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from metro import data as mdata, pipeline  # noqa: E402
from metro.config import fallback_osm_id, load_config  # noqa: E402


def _jsonable(value):
    """numpy scalars (e.g. int64 feature_version) are not JSON serializable."""
    if hasattr(value, "item"):
        return value.item()
    return str(value)


def sha(p: Path) -> str | None:
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cohort", type=Path, default=ROOT / "reference_data" / "paper_cohort.json")
    ap.add_argument("--places", nargs="*")
    ap.add_argument("--no-rebuild", action="store_true", help="Reuse cached OSM layers; rebuild stale features only.")
    ap.add_argument("--output-json", type=Path)
    args = ap.parse_args()
    warnings.simplefilter("ignore")
    cohort = json.loads(args.cohort.read_text())
    entries = cohort["cities"]
    if args.places:
        wanted = {p.casefold() for p in args.places}
        entries = [c for c in entries if c["name"].casefold() in wanted]
    log = []
    if args.output_json and args.output_json.exists():
        log = json.loads(args.output_json.read_text())
    done = {r["name"] for r in log if r.get("status") == "ok"}
    for entry in entries:
        if entry["name"] in done:
            print(f"skip {entry['name']} (already rebuilt)", flush=True)
            continue
        cfg = load_config()
        cfg["city"].update(place=entry["place"], osm_id=entry.get("osm_id") or fallback_osm_id(load_config(), entry["place"]))
        cfg["nightlights"]["enabled"] = False
        t = time.time()
        row = {"name": entry["name"], "place": entry["place"], "osm_id": cfg["city"].get("osm_id"),
               "started": datetime.now(timezone.utc).isoformat()}
        try:
            gdf, city = pipeline.run(cfg, rebuild=not args.no_rebuild)
            if city.source != "osm":
                raise RuntimeError(f"synthetic fallback: {city.source_error}")
            metro = gdf["in_metro"]
            row.update(status="ok", seconds=round(time.time() - t, 1),
                       n_land=int(len(gdf)), n_metro=int(metro.sum()),
                       metro_h3_km2=float(gdf.loc[metro, "cell_area_km2"].sum()),
                       metro_population=round(float(gdf.loc[metro, "population"].sum())),
                       n_pois=int(len(city.pois)), n_road_edges=int(len(city.roads)),
                       poi_identity=gdf.attrs.get("poi_identity"),
                       road_length_inflation=gdf.attrs.get("road_length_inflation"),
                       feature_version=gdf.attrs.get("feature_version"),
                       feature_fingerprint=gdf.attrs.get("feature_fingerprint"),
                       cbd=list(gdf.attrs.get("cbd")),
                       layers={k: {"file": p.name, "sha256": sha(p)} for k, p in mdata.layer_paths(cfg).items()},
                       features_file=pipeline.features_path(cfg).name,
                       features_sha256=sha(pipeline.features_path(cfg)))
            print(f"{entry['name']:24} ok {row['seconds']:6.1f}s land={row['n_land']:5} metro={row['n_metro']:4} "
                  f"km2={row['metro_h3_km2']:7.1f} pois={row['n_pois']} inflation={row['road_length_inflation']:.2f}", flush=True)
        except Exception as exc:
            row.update(status="error", error=f"{type(exc).__name__}: {exc}", seconds=round(time.time() - t, 1))
            print(f"{entry['name']:24} ERROR {row['error']}", flush=True)
        log = [r for r in log if r["name"] != entry["name"]] + [row]
        if args.output_json:
            args.output_json.write_text(json.dumps(log, indent=2, default=_jsonable))


if __name__ == "__main__":
    main()
