#!/usr/bin/env python3
"""Regenerate ABSTRACT.md from output/rerun_v2/paper_tables.json (no typed numbers)."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output" / "rerun_v2"


def main():
    T = json.loads((OUT / "paper_tables.json").read_text())
    C = {c["name"]: c for c in T["cities"]}
    vs = T["validation_summary"]; held = vs["held-out"]
    tables = (OUT / "paper_tables.md").read_text()
    related = (OUT / "related_work_draft.md").read_text().split("### Additional references")[0]
    related = related.replace("## Related work and positioning", "## 2. Related work and positioning")
    ratios = [(c["name"], c["metro_admin_ratio_pct"]) for c in T["cities"] if c["boundary_source"] != "point_buffer"]
    lo = min(ratios, key=lambda t: t[1]); hi = max(ratios, key=lambda t: t[1])
    cores = [c["stable_core_pct_of_base"] for c in T["cities"]]
    bin_ = [c["mean_built_frac_in_metro"] for c in T["cities"]]; bout = [c["mean_built_frac_outside_metro"] for c in T["cities"]]
    infl = [c["road_length_inflation"] for c in T["cities"]]
    th = T["thresholds"]; cth = T.get("core_thresholds") or {}
    core_share = [c["core_km2"] / c["metro_km2"] for c in T["cities"] if c.get("core_km2") and c.get("metro_km2")]
    core_pop = [c["core_population"] / c["metro_population"] for c in T["cities"] if c.get("core_population") and c.get("metro_population")]
    r60 = [c["reach60_km2"] / c["metro_km2"] for c in T["cities"] if c.get("reach60_km2") is not None and c.get("metro_km2")]
    core_iou = held.get("macro_iou_core_smod_dense_cbd")
    f2 = lambda x: "n/a" if x is None else f"{x:.2f}"
    pr, rc = held["macro_precision_smod_cbd"], held["macro_recall_smod_cbd"]
    if pr - rc > 0.15:
        balance = ("Against the urban-cluster extent, precision leads recall on the held-out cities, so "
                   "with the density floor the extent is conservative: what it selects is almost always "
                   "urban-cluster land, and the peri-urban class-21 land it omits is the low-density "
                   "fringe the floor is designed to exclude.")
    elif rc - pr > 0.15:
        balance = ("Against the urban-cluster extent, recall leads precision on the held-out cities, so "
                   "the extent over-reaches and the per-city precision column identifies where.")
    else:
        balance = ("Against the urban-cluster extent, precision and recall are balanced on the held-out "
                   "cities, so the extent neither systematically over- nor under-reaches.")

    doc = f"""# Metro-Mapping — Extended abstract (version 0.3, {T['generated_on']})

**Open-data delineation of CBD-connected built-up activity footprints for
Philippine cities: a dense core inside a settled extent, with road travel time
as the functional layer**

Every number in this document is generated from run artifacts in
`output/rerun_v2/` (`paper_tables.json`, `validation.json`, `calibration*.json`,
`rebuild_log.json`). Regenerate with `scripts/build_paper_tables.py` and
`scripts/build_abstract_md.py`; the PDF (`scripts/build_abstract_pdf.py`) reads
the same file. Do not hand-edit numbers.

## Abstract

Outside Metro Manila, Philippine metropolitan labels are widely used but lack a
consistent, reproducible boundary, and administrative limits are poor proxies
in both directions. We present an open-data method that delineates two nested
products around a core city: a **settled extent** and a **dense core**, both
CBD-connected. A city boundary plus 12 km buffer is tiled with H3 resolution-8
cells. OpenStreetMap supplies distinct establishments, physical (direction-
deduplicated) road length and water; WorldPop 2020 supplies population. A cell
enters the extent on an absolute bar: at least {th['min_poi_per_cell']}
establishments, or at least {th['min_road_km_per_cell']} km of physical road
with establishment access ≥ {th['min_establishment_access_for_road_cell']} and
a WorldPop density of at least {th['min_pop_density_for_road_cell']} persons/km²
(the Degree of Urbanisation cluster floor), or membership in a population
centre. The core applies the same rule inside the extent with a
{cth.get('min_pop_density_for_road_cell')} persons/km² floor and no land
connectors. Because Philippine commuting is road-based, inbound road travel
time to the CBD is computed for every cell as the functional layer. Bars were
calibrated on five declared cities against GHS-SMOD 2020 and frozen; twelve
held-out cities were then scored once. Held-out macro IoU is
{held['macro_iou_smod_cbd']:.2f} for the extent against the CBD-connected
urban-cluster extent (precision {held['macro_precision_smod_cbd']:.2f}, recall
{held['macro_recall_smod_cbd']:.2f}) and {f2(core_iou)} for the core against the
semi-dense-and-denser classes. The core covers {100*min(core_share):.0f}-{100*max(core_share):.0f}%
of each extent's area but {100*min(core_pop):.0f}-{100*max(core_pop):.0f}% of its
population, and {100*min(r60):.0f}-{100*max(r60):.0f}% of each extent lies within
60 free-flow minutes of the CBD. With declared PSA land areas as denominators
the same rule yields {lo[1]:.1f}% of {lo[0]}'s land and {hi[1]:.1f}% of {hi[0]}'s;
every footprint carries a stable core ({min(cores):.0f}-{max(cores):.0f}% of base
area) and a sensitivity fringe. The output is morphological plus a road-time
proxy, not a commuting-flow functional urban area.

**Keywords:** urban extent delineation; built-up footprint; Philippines;
OpenStreetMap; WorldPop; GHSL; Degree of Urbanisation; road travel time; H3.

**Interpretation boundary.** In the EU-OECD definition a functional urban area
includes a city and its commuting zone. No commuting flows are used here; road
travel time at free-flow class speeds is a lower bound on door-to-door time and
ignores congestion, waiting and ferries. Agreement with GHSL validates
morphology only.

## 1. Problem and contribution

Philippine city jurisdictions mix very different territorial forms. Puerto
Princesa City has {C['Puerto Princesa City']['admin_land_km2']:,.0f} km² of
declared land and Zamboanga City {C['Zamboanga City']['admin_land_km2']:,.0f} km²,
much of it rural; Iloilo City has {C['Iloilo City']['admin_land_km2']:,.0f} km²
and is continuously urbanised beyond its line. A boundary-keyed estimate
therefore overstates one urban system and truncates another. A single
morphological footprint calibrated to the urban-cluster extent, in turn, adds
peri-urban area faster than population. Metro-Mapping answers both with one
transparent rule applied everywhere, in two tiers, plus a road-time layer.

The contribution is methodological and operational:

1. an absolute-bar, CBD-connected delineation on an H3 lattice with explicit
   water bridging and flagged land connectors for an archipelagic country;
2. measurement corrections that matter for any OSM-based density rule:
   physical rather than directed road length (directed length was
   {min(infl):.2f}-{max(infl):.2f}× physical length in the cohort) and distinct
   rather than category-row establishments;
3. a two-tier product with declared WorldPop density floors on road-only
   cells (cluster floor for the extent, urban-centre floor for the core), so
   highway ribbons and farmland road grids cannot qualify on geometry alone;
4. inbound road travel time to the CBD as the functional layer suited to a
   country whose commuting runs on jeepneys, vans and buses;
5. a calibrate-on-declared-cities, freeze, then score-held-out-cities protocol
   against GHSL references that were never inputs, and a stable-core /
   sensitivity-fringe representation of every footprint.

{related}
## 3. Data and delineation method

| Component | Operational rule |
| --- | --- |
| Study region | Requested city boundary plus 12 km; H3 resolution 8 (about 0.8 km² per cell, actual areas used). |
| OSM evidence | Administrative boundary; establishments as distinct OSM elements with a primary (highest-weight) category; drivable roads with reciprocal directed edges collapsed to physical segments; disconnected road components retained; mapped water polygons. |
| Population | WorldPop 2020 constrained, UN-adjusted counts summed into cells from integer-aligned raster windows. |
| CBD seed | Maximum of a two-ring smoothed score (80% ranked road density, 20% ranked POI density) restricted to the core-city boundary. |
| Extent bar (tier 2) | ≥ {th['min_poi_per_cell']} distinct establishments; or ≥ {th['min_road_km_per_cell']} km physical road with establishment access ≥ {th['min_establishment_access_for_road_cell']} and WorldPop density ≥ {th['min_pop_density_for_road_cell']}/km²; or membership in a population urban centre (≥ 1,500 persons/km², ≥ 50,000 people; an H3 adaptation of DEGURBA). |
| Core bar (tier 1) | Inside the extent: ≥ {cth.get('min_poi_per_cell')} establishments; or ≥ {cth.get('min_road_km_per_cell')} km physical road with the same access guard and density ≥ {cth.get('min_pop_density_for_road_cell')}/km²; or urban-centre membership. Grown from the same seed with water bridging, no land connectors. |
| Metro component | Urban cells connected to the CBD on the H3 graph; water gaps of up to {th['bridge_gap']} rings may be bridged; supported land connectors (≥ {th['connector_min_road_km_per_cell']} km road, access ≥ {th['connector_min_establishment_access']}) may attach clusters of ≥ {th['connector_min_component_cells']} cells and stay separately flagged. |
| Travel time | Directed OSM drive graph, free-flow class speeds (motorway 70 … residential 20 km/h), Dijkstra on the reversed graph from the CBD node; cells without a node walk (4.5 km/h, ≤ 3 km) to the nearest reachable node. Reported as 30/45/60-minute reach; the optional cut `max_travel_time_min` is off. |
| Robustness | Nine-run ensemble (POI bar ±1, road bar ±0.5 km): stable core = intersection, envelope = union, fringe = envelope minus core. |
| Denominators | Declared PSA 2013 land areas; the OSM polygon (which can include water) is reported separately, as are area outside the boundary and administrative geometry excluded. |
| Provenance | Feature tables carry a fingerprint of the feature configuration and raw layer files; stale tables are rebuilt, never reused. Layer SHA-256 values are logged per city. |

## 4. Calibration and held-out validation protocol

Two GHSL products were aggregated to the same cells and used only to score the
final connected footprints:

- **GHS-SMOD 2020** (1 km, the official Degree of Urbanisation grid): class ≥ 21
  at the cell centroid for the extent, class ≥ 23 for the core. SMOD shares the
  DEGURBA concept with the WorldPop branch of the eligibility rule but is a
  different population product.
- **GHS-BUILT-S 2020** (100 m built-up surface): summed to a per-cell built-up
  fraction, cutoff 0.10 (a dense-core reference); also reported as the
  cutoff-free mean fraction inside versus outside the extent.

Each reference is restricted to the component connected to the detected CBD
with the same lattice rule. The extent road bar was chosen on the five
calibration cities (Cebu, Iloilo, Puerto Princesa, Butuan, Tagum) over a
declared grid with the density floor active; the core bars were chosen the
same way against class ≥ 23. The chosen values were frozen before the twelve
held-out cities were scored once. Not tuned: the establishment-access guard,
the two density floors, DEGURBA thresholds, bridge and connector rules, the CBD
detector, the speed table, and the reference cutoffs.

## 5. Results for the frozen 17-city cohort

{tables}

**Reading the tables.** With declared land denominators the same rule spans
{lo[1]:.1f}% in {lo[0]} and {hi[1]:.1f}% in {hi[0]}. The area-accounting
columns separate the processes a single ratio conflates. {balance} The
core answers the objection that a settled extent adds area faster than people:
it holds {100*min(core_pop):.0f}-{100*max(core_pop):.0f}% of each extent's
population on {100*min(core_share):.0f}-{100*max(core_share):.0f}% of its area.
The travel-time columns show how much of each extent is within a plausible
road commute of the CBD; they are free-flow lower bounds. Per-city rows matter
more than the averages; a large city cannot hide a weak small one.

## 6. Limitations and research agenda

- **Mapping completeness.** OSM establishment coverage varies by city; the OR
  rule cannot veto an OSM-only false positive. Table 2 precision is the check.
  Public markets, terminals and places of worship, the anchors of Philippine
  town centres, are not yet in the establishment categories.
- **Reference validity.** SMOD is a modelled 1 km product sampled at
  centroids; BUILT-S is a 2020 composite. Agreement measures morphology under
  declared cutoffs, not truth. A blinded imagery interpretation of fringe
  cells remains to be done; PSA urban/rural barangays are the native
  Philippine reference and should be added.
- **Travel-time proxy.** Free-flow class speeds ignore congestion, waiting,
  transfers and ferries; jeepney and van route relations are not used.
- **Water connectivity.** Lattice adjacency connects opposite riverbanks
  whether or not a bridge exists, and the water bridge is geometric, not a
  ferry link.
- **Envelope and geometry.** The 12 km envelope can clip large conurbations
  (Cebu has {C['Cebu City']['n_metro_edge']} extent cells on the grid edge);
  OSM boundaries may include water; Surigao uses a proxy circle.
- **Scope.** Cell-level land valuation is outside this work. The repository's
  commercial land-price model is an unrelated experiment and is not reported.

## 7. Reproducibility

```bash
python scripts/rebuild_cohort.py --output-json output/rerun_v2/rebuild_log.json
python scripts/validate_ghsl.py --calibrate --tier extent --output-json output/rerun_v2/calibration_extent_floor.json
python scripts/validate_ghsl.py --calibrate --tier core --output-json output/rerun_v2/calibration_core.json
python scripts/export_webapp.py --places <cohort places>
python scripts/validate_ghsl.py --output-json output/rerun_v2/validation.json --output-md output/rerun_v2/validation.md
python scripts/build_paper_tables.py && python scripts/build_abstract_md.py
python scripts/build_abstract_figures.py && python scripts/build_abstract_pdf.py
```

Inputs: OSM via OSMnx (layers refetched 2026-09-13, SHA-256 in
`rebuild_log.json`), WorldPop 2020, GHS-SMOD R2023A V2, GHS-BUILT-S R2023A
100 m tiles R8_C30, R8_C31, R9_C31, PSA 2013 land areas. Full reference list:
see the PDF (`output/pdf/metro_mapping_extended_abstract.pdf`).
"""
    (ROOT / "ABSTRACT.md").write_text(doc)
    print("wrote ABSTRACT.md")


if __name__ == "__main__":
    main()
