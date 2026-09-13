#!/usr/bin/env python3
"""Generate the paper's tables from versioned run artifacts (no hand-typed numbers).

Inputs (all produced by other scripts):
    webapp/data/manifest.json               export_webapp.py (areas, PSA denominators, sensitivity)
    output/rerun_v2/validation.json         validate_ghsl.py (held-out / calibration scores)
    output/rerun_v2/rebuild_log.json        rebuild_cohort.py (layer hashes, timings)
    output/rerun_v2/calibration.json        validate_ghsl.py --calibrate (threshold grid)
    reference_data/paper_cohort.json        frozen cohort and roles

Outputs:
    output/rerun_v2/paper_tables.json       machine-readable tables + provenance
    output/rerun_v2/paper_tables.md         Markdown tables for ABSTRACT.md / README.md
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output" / "rerun_v2"


def load(path: Path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


def fmt(x, n=1, suffix=""):
    return "—" if x is None else f"{x:,.{n}f}{suffix}"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--manifest", type=Path, default=ROOT / "webapp" / "data" / "manifest.json")
    ap.add_argument("--validation", type=Path, default=OUT / "validation.json")
    ap.add_argument("--rebuild-log", type=Path, default=OUT / "rebuild_log.json")
    ap.add_argument("--calibration", type=Path, default=OUT / "calibration.json")
    ap.add_argument("--cohort", type=Path, default=ROOT / "reference_data" / "paper_cohort.json")
    args = ap.parse_args()

    cohort = load(args.cohort)
    manifest = load(args.manifest)
    validation = load(args.validation, {"summary": {}, "cities": []})
    rebuild = {r["name"]: r for r in load(args.rebuild_log, [])}
    calibration = load(args.calibration)
    by_slug = {c["slug"]: c for c in manifest["cities"]}
    scores = {c["name"]: c for c in validation.get("cities", [])}
    calib = set(cohort.get("calibration_cities", []))

    rows = []
    for entry in cohort["cities"]:
        m = by_slug.get(entry["slug"])
        if m is None:
            raise SystemExit(f"{entry['name']} missing from manifest; export it first")
        v = scores.get(entry["name"])
        base = (v or {}).get("scores", {}).get("base", {})
        smod = base.get("smod_cbd", {})
        built = base.get("built_cbd", {})
        core = (v or {}).get("scores", {}).get("stable_core", {}).get("smod_cbd", {})
        env = (v or {}).get("scores", {}).get("envelope", {}).get("smod_cbd", {})
        rows.append({
            "name": entry["name"], "role": "calibration" if entry["name"] in calib else "held-out",
            "osm_id": m.get("osm_id"), "boundary_source": m.get("boundary_source"),
            "admin_geometry_km2": m.get("admin_geometry_km2", m.get("city_km2")),
            "admin_land_km2": m.get("admin_land_km2"),
            "metro_km2": m.get("metro_km2"), "metro_admin_ratio_pct": m.get("metro_admin_ratio_pct"),
            "metro_outside_admin_km2": m.get("metro_outside_admin_km2"),
            "admin_land_excluded_km2": m.get("admin_land_excluded_km2"),
            "stable_core_km2": m.get("stable_core_km2"),
            "stable_core_pct_of_base": m.get("stable_core_pct_of_base"),
            "sensitivity_fringe_km2": m.get("sensitivity_fringe_km2"),
            "metro_population": m.get("metro_population"),
            "n_metro": m.get("n_metro"), "n_metro_edge": m.get("n_metro_edge"),
            "n_urban_centre": m.get("n_urban_centre"),
            "smod_ref_km2": (v or {}).get("reference_km2", {}).get("smod_cbd"),
            "smod_precision": smod.get("precision"), "smod_recall": smod.get("recall"),
            "smod_iou": smod.get("iou"), "smod_core_iou": core.get("iou"), "smod_env_iou": env.get("iou"),
            "built_iou": built.get("iou"),
            "mean_built_frac_in_metro": (v or {}).get("mean_built_frac_in_metro"),
            "mean_built_frac_outside_metro": (v or {}).get("mean_built_frac_outside_metro"),
            "core_km2": m.get("core_km2"), "core_population": m.get("core_population"),
            "n_core": m.get("n_core"),
            "core_precision": (v or {}).get("scores", {}).get("core", {}).get("smod_dense_cbd", {}).get("precision"),
            "core_recall": (v or {}).get("scores", {}).get("core", {}).get("smod_dense_cbd", {}).get("recall"),
            "core_iou": (v or {}).get("scores", {}).get("core", {}).get("smod_dense_cbd", {}).get("iou"),
            "smod_dense_ref_km2": (v or {}).get("reference_km2", {}).get("smod_dense_cbd"),
            "extent_iou_smod_dense": base.get("smod_dense_cbd", {}).get("iou"),
            "reach45_km2": ((m.get("travel_time") or {}).get("reach", {}).get("45") or {}).get("km2"),
            "reach45_population": ((m.get("travel_time") or {}).get("reach", {}).get("45") or {}).get("population"),
            "reach60_km2": ((m.get("travel_time") or {}).get("reach", {}).get("60") or {}).get("km2"),
            "reach60_population": ((m.get("travel_time") or {}).get("reach", {}).get("60") or {}).get("population"),
            "tt_extent_median_min": (m.get("travel_time") or {}).get("extent_median_min"),
            "tt_extent_p90_min": (m.get("travel_time") or {}).get("extent_p90_min"),
            "road_length_inflation": (m.get("provenance") or {}).get("road_length_inflation"),
            "poi_identity": (m.get("provenance") or {}).get("poi_identity"),
            "feature_fingerprint": (m.get("provenance") or {}).get("feature_fingerprint"),
            "layers_sha256": {k: v_["sha256"][:12] for k, v_ in (rebuild.get(entry["name"], {}).get("layers") or {}).items()},
        })

    thresholds = (manifest["cities"][0].get("provenance") or {}).get("metro_thresholds")
    core_thresholds = (manifest["cities"][0].get("provenance") or {}).get("core_thresholds")
    tables = {
        "generated_on": date.today().isoformat(),
        "cohort": {"n": len(rows), "calibration_cities": sorted(calib),
                   "h3_resolution": cohort.get("h3_resolution"), "study_buffer_km": cohort.get("study_buffer_km")},
        "thresholds": thresholds, "core_thresholds": core_thresholds,
        "feature_version": (manifest["cities"][0].get("provenance") or {}).get("feature_version"),
        "validation_summary": validation.get("summary", {}),
        "calibration": None if not calibration else {
            "reference": calibration.get("reference"),
            "grid": calibration.get("grid"),
        },
        "cities": rows,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "paper_tables.json").write_text(json.dumps(tables, indent=2))

    md = []
    md.append("Table 1. Administrative land, delineated footprint and robustness (feature version "
              f"{tables['feature_version']}, H3 res {tables['cohort']['h3_resolution']}, "
              f"{tables['cohort']['study_buffer_km']:g} km envelope). PSA land = declared 2013 land area; "
              "Outside = selected area beyond the OSM administrative geometry; Excluded = OSM administrative "
              "geometry inside the analysed grid that the footprint leaves out (can exceed PSA land where the OSM "
              "relation includes water or the reachability grid retains near-shore cells); Core = share of the "
              "footprint selected under all nine POI/road settings.\n")
    md.append("| City | Role | PSA land km² | Metro km² | Metro / PSA land | Outside km² | Excluded km² | Core % | Fringe km² | Metro pop. (2020) |")
    md.append("| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for r in rows:
        name = r["name"] + (" †" if r["boundary_source"] == "point_buffer" else "")
        md.append(f"| {name} | {r['role']} | {fmt(r['admin_land_km2'], 1)} | {fmt(r['metro_km2'], 1)} | "
                  f"{fmt(r['metro_admin_ratio_pct'], 1, '%')} | {fmt(r['metro_outside_admin_km2'], 1)} | "
                  f"{fmt(r['admin_land_excluded_km2'], 1)} | {fmt(r['stable_core_pct_of_base'], 0)} | "
                  f"{fmt(r['sensitivity_fringe_km2'], 1)} | {fmt(r['metro_population'], 0)} |")
    md.append("\n† OSM exposes only a city node; the analysed boundary is an 8 km proxy circle, so Outside/Excluded are not meaningful.\n")
    md.append("Table 2. Agreement of the CBD-connected footprint with GHSL references that were never inputs. "
              "SMOD-CBD = GHS-SMOD 2020 class ≥ 21 at the cell centroid, restricted to the CBD-connected component; "
              "Built-CBD = GHS-BUILT-S 2020 built-up fraction ≥ 0.10, same restriction (a dense-core reference: "
              "only the most built cells reach 10% built surface per ~0.8 km² hexagon). Built frac. in / out = mean "
              "GHS-BUILT-S built-up fraction of cells inside versus outside the footprint, a cutoff-free contrast. "
              "Area-weighted.\n")
    md.append("| City | Role | Metro km² | SMOD-CBD km² | Precision | Recall | IoU | Core IoU | Envelope IoU | Built-CBD IoU | Built frac. in / out |")
    md.append("| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for r in rows:
        md.append(f"| {r['name']} | {r['role']} | {fmt(r['metro_km2'], 1)} | {fmt(r['smod_ref_km2'], 1)} | "
                  f"{fmt(r['smod_precision'], 2)} | {fmt(r['smod_recall'], 2)} | {fmt(r['smod_iou'], 2)} | "
                  f"{fmt(r['smod_core_iou'], 2)} | {fmt(r['smod_env_iou'], 2)} | {fmt(r['built_iou'], 2)} | "
                  f"{fmt(r['mean_built_frac_in_metro'], 3)} / {fmt(r['mean_built_frac_outside_metro'], 3)} |")
    md.append("\nTable 3. Two tiers and road-based reach. Core = tier 1 (stricter bars, urban-centre density floor, "
              "no land connectors) scored against GHS-SMOD class ≥ 23 (semi-dense cluster and denser), CBD-connected. "
              "≤45 / ≤60 min = extent area and population within that free-flow road travel time of the CBD "
              "(class speeds, no congestion; a lower bound on door-to-door time).\n")
    md.append("| City | Extent km² | Core km² | Core pop. | Core P | Core R | Core IoU (SMOD≥23) | Extent ≤45 min km² (pop.) | Extent ≤60 min km² (pop.) | Extent median / p90 min |")
    md.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for r in rows:
        md.append(f"| {r['name']} | {fmt(r['metro_km2'], 1)} | {fmt(r['core_km2'], 1)} | {fmt(r['core_population'], 0)} | "
                  f"{fmt(r['core_precision'], 2)} | {fmt(r['core_recall'], 2)} | {fmt(r['core_iou'], 2)} | "
                  f"{fmt(r['reach45_km2'], 1)} ({fmt(r['reach45_population'], 0)}) | "
                  f"{fmt(r['reach60_km2'], 1)} ({fmt(r['reach60_population'], 0)}) | "
                  f"{fmt(r['tt_extent_median_min'], 0)} / {fmt(r['tt_extent_p90_min'], 0)} |")
    vs = tables["validation_summary"]
    if vs:
        md.append("\nMacro averages: " + "; ".join(
            f"{role}: n={s['n']}, extent SMOD-CBD IoU {s['macro_iou_smod_cbd']:.2f} "
            f"(P {s['macro_precision_smod_cbd']:.2f}, R {s['macro_recall_smod_cbd']:.2f}), "
            f"Built-CBD IoU {s['macro_iou_built_cbd']:.2f}"
            + (f", core SMOD≥23 IoU {s['macro_iou_core_smod_dense_cbd']:.2f} "
               f"(P {s['macro_precision_core_smod_dense_cbd']:.2f}, R {s['macro_recall_core_smod_dense_cbd']:.2f})"
               if s.get('macro_iou_core_smod_dense_cbd') is not None else "")
            for role, s in vs.items()) + ".\n")
    if thresholds:
        md.append("Extent thresholds (frozen): " + ", ".join(f"{k}={v}" for k, v in thresholds.items()) + "\n")
    if core_thresholds:
        md.append("Core thresholds (frozen): " + ", ".join(f"{k}={v}" for k, v in core_thresholds.items()) + "\n")
    (OUT / "paper_tables.md").write_text("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
