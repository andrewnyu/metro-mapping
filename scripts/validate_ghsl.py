#!/usr/bin/env python3
"""External validation of the delineated footprint against GHSL (read-only).

Scores the FINAL connected footprint (and its stable core / sensitivity
envelope) against two references that were never inputs to delineation:

  * GHS-SMOD 2020 Degree of Urbanisation class >= `validation.ghsl.smod_min_class`
    at the cell centroid, restricted to the component connected to the detected
    CBD with the same lattice/water-bridge rule as the delineation (primary).
    The unconnected "all SMOD urban cells in the study grid" version is also
    reported so the effect of the connectivity rule is visible.
  * GHS-BUILT-S 2020 built-up fraction >= `validation.ghsl.builtup_fraction_min`
    (secondary, remote-sensing based; same connected/unconnected variants).

Two modes:

  python scripts/validate_ghsl.py                       # evaluate the frozen cohort
  python scripts/validate_ghsl.py --calibrate           # threshold grid on calibration cities only

Calibration evaluates a declared grid of POI/road bars on the cohort's
`calibration_cities` and reports mean IoU per setting plus the mean over each
setting's 3x3 neighbourhood, so a stable region can be chosen rather than a
sharp optimum. Held-out cities are never scored in calibration mode. After the
bars are frozen in config.yaml, run without --calibrate and report the
held-out rows.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd  # noqa: E402

from metro import ghsl, grid, landvalue, pipeline, sensitivity, traveltime  # noqa: E402
from metro.config import load_config, merge_overrides  # noqa: E402

COHORT = ROOT / "reference_data" / "paper_cohort.json"


def load_cohort(path: Path = COHORT) -> dict:
    return json.loads(path.read_text())


def city_config(entry: dict):
    cfg = load_config()
    cfg["city"]["place"] = entry["place"]
    cfg["city"]["osm_id"] = entry.get("osm_id")
    cfg["nightlights"]["enabled"] = False
    return cfg


def cbd_connected(cfg, gdf, mask) -> pd.Series:
    """Restrict a reference mask to the component connected to the CBD.

    Mirrors the delineation's connectivity: adjacent cells connect, short
    non-land gaps may be bridged, ordinary land gaps are never skipped. This
    makes 'CBD-connected footprint' comparable with 'CBD-connected reference'.
    """
    allowed = set(gdf.index[mask.astype(bool)])
    if not allowed:
        return pd.Series(False, index=gdf.index)
    cbd_lat, cbd_lng = gdf.attrs["cbd"]
    seed = grid.latlng_to_cell(cbd_lat, cbd_lng, cfg["grid"]["h3_resolution"])
    if seed not in allowed:
        seed = min(allowed, key=lambda c: (gdf.at[c, "dist_cbd_km"], c))
    comp = landvalue._connected_component(
        seed, allowed, bridge=int(cfg["metro"].get("bridge_gap", 2)), land=set(gdf.index))
    return pd.Series(gdf.index.isin(comp), index=gdf.index)


def reference_masks(cfg, gdf) -> dict[str, pd.Series]:
    v = cfg["validation"]["ghsl"]
    smod_any = gdf["ghs_smod"] >= int(v.get("smod_min_class", 21))
    smod_dense_any = gdf["ghs_smod"] >= int(v.get("smod_core_min_class", 23))
    built_any = gdf["ghs_built_frac"] >= float(v.get("builtup_fraction_min", 0.10))
    return {
        "smod_cbd": cbd_connected(cfg, gdf, smod_any),
        "smod_any": smod_any,
        "smod_dense_cbd": cbd_connected(cfg, gdf, smod_dense_any),
        "smod_dense_any": smod_dense_any,
        "built_cbd": cbd_connected(cfg, gdf, built_any),
        "built_any": built_any,
    }


def prepare(entry: dict, with_ghsl: bool = True):
    cfg = city_config(entry)
    gdf, city = pipeline.run(cfg)
    if city.source != "osm":
        raise RuntimeError(f"{entry['name']}: real OSM layers required ({city.source_error})")
    if with_ghsl:
        gdf = ghsl.attach_ghsl(cfg, gdf)
    return cfg, gdf, city


def evaluate_city(entry: dict, with_sensitivity: bool = True) -> dict:
    cfg, gdf, city = prepare(entry)
    refs = reference_masks(cfg, gdf)
    area = gdf["cell_area_km2"]
    preds = {"base": gdf["in_metro"].astype(bool)}
    if "in_metro_core" in gdf.columns:
        preds["core"] = gdf["in_metro_core"].astype(bool)
    if "tt_cbd_min" in gdf.columns:
        for cut in (45, 60):
            preds[f"extent_{cut}min"] = gdf["in_metro"].astype(bool) & gdf["tt_cbd_min"].le(cut).fillna(False)
    sens = None
    if with_sensitivity:
        masks, sens = sensitivity.threshold_sensitivity(cfg, gdf)
        preds["stable_core"] = masks["stable_core"]
        preds["envelope"] = masks["envelope"]
    scores = {p: {r: ghsl.area_metrics(pm, rm, area) for r, rm in refs.items()}
              for p, pm in preds.items()}
    metro = gdf["in_metro"]
    return {
        "name": entry["name"], "place": entry["place"], "osm_id": cfg["city"].get("osm_id"),
        "role": entry.get("role"),
        "feature_version": gdf.attrs.get("feature_version"),
        "feature_fingerprint": gdf.attrs.get("feature_fingerprint"),
        "metro_cells": int(metro.sum()), "metro_h3_km2": float(area[metro].sum()),
        "metro_population": round(float(gdf.loc[metro, "population"].sum())),
        "core_cells": int(preds["core"].sum()) if "core" in preds else None,
        "core_h3_km2": float(area[preds["core"]].sum()) if "core" in preds else None,
        "core_population": round(float(gdf.loc[preds["core"], "population"].sum())) if "core" in preds else None,
        "reach": traveltime.reach_summary(cfg, gdf),
        "reference_km2": {r: float(area[m].sum()) for r, m in refs.items()},
        "mean_built_frac_in_metro": float(gdf.loc[metro, "ghs_built_frac"].mean()) if metro.any() else None,
        "mean_built_frac_outside_metro": float(gdf.loc[~metro, "ghs_built_frac"].mean()) if (~metro).any() else None,
        "scores": scores, "sensitivity": sens,
    }


def calibrate(cohort: dict, poi_grid, road_grid, reference: str = "smod_cbd",
              tier: str = "extent") -> dict:
    names = set(cohort["calibration_cities"])
    entries = [c for c in cohort["cities"] if c["name"] in names]
    prepared = [prepare(e) for e in entries]
    table = []
    for poi in poi_grid:
        for road in road_grid:
            ious = {}
            for (cfg, gdf, city), entry in zip(prepared, entries):
                if tier == "core":
                    alt = merge_overrides(cfg, {"metro_core": {
                        "min_poi_per_cell": poi, "min_road_km_per_cell": road}})
                    column = "in_metro_core"
                else:
                    alt = merge_overrides(cfg, {"metro": {
                        "min_poi_per_cell": poi, "min_road_km_per_cell": road,
                        # scale the connector support bar with the main road bar
                        "connector_min_road_km_per_cell": road / 2.0,
                    }})
                    column = "in_metro"
                out = landvalue.delineate_metro(alt, gdf)
                refs = reference_masks(alt, gdf)
                m = ghsl.area_metrics(out[column], refs[reference], gdf["cell_area_km2"])
                ious[entry["name"]] = m["iou"]
            table.append({"min_poi_per_cell": poi, "min_road_km_per_cell": road,
                          "per_city_iou": ious,
                          "mean_iou": float(pd.Series(ious).mean()),
                          "min_iou": float(pd.Series(ious).min())})
    frame = pd.DataFrame(table)
    # 3x3 neighbourhood mean over the declared grid (stability, not sharpness)
    pivot = frame.pivot(index="min_poi_per_cell", columns="min_road_km_per_cell", values="mean_iou")
    nb = pivot.copy()
    for i, poi in enumerate(pivot.index):
        for j, road in enumerate(pivot.columns):
            block = pivot.iloc[max(0, i - 1): i + 2, max(0, j - 1): j + 2]
            nb.loc[poi, road] = float(block.stack().mean())
    frame["neighbourhood_mean_iou"] = [
        float(nb.loc[r["min_poi_per_cell"], r["min_road_km_per_cell"]]) for _, r in frame.iterrows()]
    return {"reference": reference, "tier": tier, "calibration_cities": sorted(names),
            "grid": frame.to_dict(orient="records")}


def _fmt(x, n=2):
    return "—" if x is None else f"{x:.{n}f}"


def markdown_table(results: list[dict]) -> str:
    lines = ["| City | Role | Metro km² | SMOD-CBD km² | P | R | IoU | core IoU | env IoU | Built-CBD IoU |",
             "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for r in results:
        s = r["scores"]
        base = s["base"]["smod_cbd"]
        core = s.get("stable_core", {}).get("smod_cbd", {})
        env = s.get("envelope", {}).get("smod_cbd", {})
        built = s["base"]["built_cbd"]
        lines.append(
            f"| {r['name']} | {r.get('role') or ''} | {r['metro_h3_km2']:.1f} | "
            f"{r['reference_km2']['smod_cbd']:.1f} | {_fmt(base['precision'])} | {_fmt(base['recall'])} | "
            f"{_fmt(base['iou'])} | {_fmt(core.get('iou'))} | {_fmt(env.get('iou'))} | {_fmt(built['iou'])} |")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cohort", type=Path, default=COHORT)
    ap.add_argument("--places", nargs="*", help="Subset of cohort city names.")
    ap.add_argument("--calibrate", action="store_true")
    ap.add_argument("--poi-grid", type=float, nargs="*", default=[2, 3, 4])
    ap.add_argument("--road-grid", type=float, nargs="*", default=[1.0, 1.5, 2.0, 2.5, 3.0, 4.0])
    ap.add_argument("--reference", default=None,
                    choices=["smod_cbd", "smod_any", "smod_dense_cbd", "smod_dense_any", "built_cbd", "built_any"])
    ap.add_argument("--tier", default="extent", choices=["extent", "core"])
    ap.add_argument("--no-sensitivity", action="store_true")
    ap.add_argument("--output-json", type=Path)
    ap.add_argument("--output-md", type=Path)
    args = ap.parse_args()

    cohort = load_cohort(args.cohort)
    calibration = set(cohort.get("calibration_cities", []))
    for c in cohort["cities"]:
        c["role"] = "calibration" if c["name"] in calibration else "held-out"

    if args.calibrate:
        reference = args.reference or ("smod_dense_cbd" if args.tier == "core" else "smod_cbd")
        result = calibrate(cohort, args.poi_grid, args.road_grid, reference, tier=args.tier)
        frame = pd.DataFrame(result["grid"]).sort_values("neighbourhood_mean_iou", ascending=False)
        print(frame[["min_poi_per_cell", "min_road_km_per_cell", "mean_iou", "min_iou",
                     "neighbourhood_mean_iou"]].to_string(index=False))
        if args.output_json:
            args.output_json.write_text(json.dumps(
                result, indent=2, default=lambda v: v.item() if hasattr(v, "item") else str(v)))
        return

    entries = cohort["cities"]
    if args.places:
        wanted = {p.casefold() for p in args.places}
        entries = [c for c in entries if c["name"].casefold() in wanted]
    results, failures = [], []
    for entry in entries:
        try:
            r = evaluate_city(entry, with_sensitivity=not args.no_sensitivity)
            results.append(r)
            b = r["scores"]["base"]["smod_cbd"]
            print(f"{entry['name'][:24]:24} {r['role']:11} metro={r['metro_h3_km2']:7.1f} "
                  f"ref={r['reference_km2']['smod_cbd']:7.1f} P={_fmt(b['precision'])} "
                  f"R={_fmt(b['recall'])} IoU={_fmt(b['iou'])}", flush=True)
        except Exception as exc:
            failures.append(entry["name"])
            print(f"ERROR {entry['name']}: {type(exc).__name__}: {exc}", flush=True)
    summary = {}
    for role in ("calibration", "held-out"):
        rows = [r for r in results if r["role"] == role]
        if rows:
            summary[role] = {
                "n": len(rows),
                "macro_iou_smod_cbd": float(pd.Series([r["scores"]["base"]["smod_cbd"]["iou"] for r in rows]).mean()),
                "macro_precision_smod_cbd": float(pd.Series([r["scores"]["base"]["smod_cbd"]["precision"] for r in rows]).mean()),
                "macro_recall_smod_cbd": float(pd.Series([r["scores"]["base"]["smod_cbd"]["recall"] for r in rows]).mean()),
                "macro_iou_built_cbd": float(pd.Series([r["scores"]["base"]["built_cbd"]["iou"] for r in rows]).mean()),
                "macro_iou_core_smod_dense_cbd": float(pd.Series(
                    [r["scores"]["core"]["smod_dense_cbd"]["iou"] for r in rows if "core" in r["scores"]]).mean())
                if all("core" in r["scores"] for r in rows) else None,
                "macro_precision_core_smod_dense_cbd": float(pd.Series(
                    [r["scores"]["core"]["smod_dense_cbd"]["precision"] for r in rows if "core" in r["scores"]]).mean())
                if all("core" in r["scores"] for r in rows) else None,
                "macro_recall_core_smod_dense_cbd": float(pd.Series(
                    [r["scores"]["core"]["smod_dense_cbd"]["recall"] for r in rows if "core" in r["scores"]]).mean())
                if all("core" in r["scores"] for r in rows) else None,
            }
    print(json.dumps(summary, indent=2))
    if args.output_json:
        args.output_json.write_text(json.dumps(
            {"summary": summary, "cities": results}, indent=2,
            default=lambda v: v.item() if hasattr(v, "item") else str(v)))
    if args.output_md:
        args.output_md.write_text(markdown_table(results) + "\n")
    if failures:
        raise SystemExit(f"Incomplete validation: {', '.join(failures)}")


if __name__ == "__main__":
    main()
