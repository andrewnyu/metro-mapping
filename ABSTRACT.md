# Metro-Mapping — Extended abstract (version 0.3, 2026-09-13)

**Open-data delineation of CBD-connected built-up activity footprints for
Philippine cities: a dense core inside a settled extent, with road travel time
as the functional layer**

Every number in this document is generated from run artifacts in
`output/rerun_v2/` (`paper_tables.json`, `validation.json`, `calibration*.json`,
`rebuild_log.json`). Regenerate with `scripts/build_paper_tables.py` and
`scripts/build_abstract_md.py`; the PDF (`scripts/build_abstract_pdf.py`) reads
the same file. Do not hand-edit numbers.

## Abstract

Outside Metro Manila, metropolitan labels in the Philippines are widely used
but lack consistent, reproducible boundaries. Administrative limits may
include vast rural territories or truncate continuous urban development. We
present an open-data method that delineates two nested, CBD-connected products
around a core city: a settled extent and a dense core.

The method combines OpenStreetMap establishments, physical road length, and
water features with WorldPop 2020 population on an H3 grid. Cells qualify
through fixed activity and population thresholds, after which only the
component connected to the detected CBD is retained. Inbound road travel time
provides a functional measure of metropolitan accessibility suited to the
road-based nature of Philippine commuting.

Thresholds were calibrated against GHS-SMOD 2020 in five cities and evaluated
unchanged in twelve held-out cities. Held-out macro intersection-over-union was
0.41 for settled extents and 0.56 for
dense cores, while extent precision was
0.89 and recall was
0.43. Dense cores contained
37-98% of each extent's population
while occupying 18-82% of its
area. Relative to declared Philippine Statistics Authority land areas, the
method contracted Puerto Princesa City's footprint to 2.4% while expanding
Iloilo City's to 334.2%, showing that one rule can handle both rural
jurisdictions and cross-boundary conurbations. Sensitivity tests identified a
stable core in every footprint.

The delineations provide a consistent basis for metropolitan transport and
infrastructure planning, coordination across local-government boundaries,
identification of underserved growth corridors, and more connected,
inclusive, and resilient urban development. Incorporating mapped
public-transport routes could further strengthen their representation of
commuter accessibility.

**Keywords:** urban extent delineation; built-up footprint; Philippines;
OpenStreetMap; WorldPop; GHSL; Degree of Urbanisation; road travel time; H3.

**Interpretation boundary.** In the EU-OECD definition a functional urban area
includes a city and its commuting zone. No commuting flows are used here; road
travel time at free-flow class speeds is a lower bound on door-to-door time and
ignores congestion, waiting and ferries. Agreement with GHSL validates
morphology only.

## 1. Problem and contribution

Philippine city jurisdictions mix very different territorial forms. Puerto
Princesa City has 2,381 km² of
declared land and Zamboanga City 1,415 km²,
much of it rural; Iloilo City has 78 km²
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
   1.92-2.00× physical length in the cohort) and distinct
   rather than category-row establishments;
3. a two-tier product with declared WorldPop density floors on road-only
   cells (cluster floor for the extent, urban-centre floor for the core), so
   highway ribbons and farmland road grids cannot qualify on geometry alone;
4. inbound road travel time to the CBD as the functional layer suited to a
   country whose commuting runs on jeepneys, vans and buses;
5. a calibrate-on-declared-cities, freeze, then score-held-out-cities protocol
   against GHSL references that were never inputs, and a stable-core /
   sensitivity-fringe representation of every footprint.

## 2. Related work and positioning

**Delineating urban extent from gridded data.** The Global Human Settlement
Layer's Urban Centre Database and the GHS-SMOD grid apply the Degree of
Urbanisation to a 1 km population grid built from satellite-derived built-up
surface [Florczyk et al. 2019; Dijkstra et al. 2021]. Rozenfeld et al. [2008,
2011] and Arcaute et al. [2015] define cities by clustering contiguous
populated or built cells (the City Clustering Algorithm), and Moreno-Monroy,
Schiavina and Veneri [2021] extend the EU-OECD functional urban area
definition to a global grid using commuting-probability models when flow data
are absent. The Atlas of Urban Expansion [Angel et al. 2016] delineates
built-up extents from imagery for a global city sample. Our method is closest
to the clustering family: it grows a contiguous component from a detected
downtown on an H3 lattice, but its eligibility bar combines volunteered
mapping (establishments and physical road length) with a gridded population
centre, and it treats water crossings and land connectors explicitly for an
archipelagic country.

**OpenStreetMap as evidence.** Barrington-Leigh and Millard-Ball [2017]
estimate that the global OSM road network was over 80 percent complete, with
completeness varying strongly by country and settlement size; POI coverage is
known to be thinner and biased toward larger cities in the Global South
[Haklay 2010; Zhang and Zhao 2022]. We therefore never rely on OSM alone: a
road-only cell must be corroborated by nearby establishment access, and a
WorldPop urban centre can qualify cells that OSM misses, as happened in
Butuan.

**Philippine context.** Outside Metro Manila, the Philippine Statistics
Authority classifies barangays as urban or rural [PSA 2020], and regional
development plans refer to "Metro Cebu", "Metro Davao" and "Metro Iloilo"
without a statutory boundary. Prior Philippine work has forecast population
distribution for individual cities from remote sensing [e.g. the Iloilo
forecasting study in the repository's reference set], but we are not aware of
a reproducible open-data delineation applied uniformly across secondary
cities.

**What is new here.** (1) A single absolute rule, applied without per-city
tuning, that contracts large rural chartered cities and crosses local
government lines in conurbations; (2) explicit water-bridge and flagged
land-connector logic for island cities; (3) a fully open, cache-fingerprinted
pipeline whose thresholds are calibrated on declared cities and evaluated on
held-out cities against GHS-SMOD and GHS-BUILT-S; and (4) a stable-core and
sensitivity-fringe representation of every footprint. We do not claim
equivalence with the official 1 km DEGURBA product, and we do not claim a
commuting-defined functional urban area.


## 3. Data and delineation method

| Component | Operational rule |
| --- | --- |
| Study region | Requested city boundary plus 12 km; H3 resolution 8 (about 0.8 km² per cell, actual areas used). |
| OSM evidence | Administrative boundary; establishments as distinct OSM elements with a primary (highest-weight) category; drivable roads with reciprocal directed edges collapsed to physical segments; disconnected road components retained; mapped water polygons. |
| Population | WorldPop 2020 constrained, UN-adjusted counts summed into cells from integer-aligned raster windows. |
| CBD seed | Maximum of a two-ring smoothed score (80% ranked road density, 20% ranked POI density) restricted to the core-city boundary. |
| Extent bar (tier 2) | ≥ 3 distinct establishments; or ≥ 0.75 km physical road with establishment access ≥ 3.0 and WorldPop density ≥ 300/km²; or membership in a population urban centre (≥ 1,500 persons/km², ≥ 50,000 people; an H3 adaptation of DEGURBA). |
| Core bar (tier 1) | Inside the extent: ≥ 3 establishments; or ≥ 1.0 km physical road with the same access guard and density ≥ 1500/km²; or urban-centre membership. Grown from the same seed with water bridging, no land connectors. |
| Metro component | Urban cells connected to the CBD on the H3 graph; water gaps of up to 2 rings may be bridged; supported land connectors (≥ 0.4 km road, access ≥ 3.0) may attach clusters of ≥ 12 cells and stay separately flagged. |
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

Table 1. Administrative land, delineated footprint and robustness (feature version 2, H3 res 8, 12 km envelope). PSA land = declared 2013 land area; Outside = selected area beyond the OSM administrative geometry; Excluded = OSM administrative geometry inside the analysed grid that the footprint leaves out (can exceed PSA land where the OSM relation includes water or the reachability grid retains near-shore cells); Core = share of the footprint selected under all nine POI/road settings.

| City | Role | PSA land km² | Metro km² | Metro / PSA land | Outside km² | Excluded km² | Core % | Fringe km² | Metro pop. (2020) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Bacolod City | held-out | 160.7 | 187.2 | 116.5% | 74.4 | 199.5 | 100 | 7.1 | 711,504 |
| Butuan City | calibration | 816.6 | 80.4 | 9.8% | 0.0 | 558.5 | 92 | 9.9 | 193,796 |
| Cagayan de Oro | held-out | 412.8 | 182.0 | 44.1% | 75.0 | 423.9 | 98 | 13.8 | 923,454 |
| Cebu City | calibration | 315.0 | 355.0 | 112.7% | 269.8 | 220.5 | 96 | 29.6 | 2,929,949 |
| Davao City | held-out | 2,443.6 | 353.2 | 14.5% | 62.8 | 2,199.8 | 96 | 21.5 | 1,687,714 |
| Dumaguete City | held-out | 33.6 | 85.1 | 253.1% | 51.3 | 69.0 | 94 | 12.0 | 266,938 |
| Iloilo City | calibration | 78.3 | 261.8 | 334.2% | 188.5 | 32.7 | 88 | 46.2 | 768,092 |
| Kalibo | held-out | 50.8 | 100.0 | 197.0% | 72.8 | 260.8 | 81 | 40.5 | 216,648 |
| Ormoc City | held-out | 613.6 | 79.5 | 13.0% | 15.6 | 469.5 | 83 | 24.9 | 189,403 |
| Puerto Princesa City | calibration | 2,381.0 | 56.9 | 2.4% | 0.0 | 4,772.4 | 90 | 7.4 | 187,224 |
| San Carlos City | held-out | 451.5 | 23.8 | 5.3% | 2.4 | 638.9 | 83 | 6.4 | 70,449 |
| Surigao City † | held-out | 173.9 | 51.5 | 29.6% | 8.4 | 149.8 | 79 | 13.9 | 139,297 |
| Tacloban City | held-out | 201.7 | 119.3 | 59.1% | 78.7 | 112.1 | 80 | 42.8 | 327,338 |
| Tagbilaran City | held-out | 36.5 | 82.4 | 225.8% | 53.2 | 23.7 | 94 | 39.3 | 190,432 |
| Tagum City | calibration | 195.8 | 105.1 | 53.7% | 31.0 | 172.6 | 95 | 7.5 | 382,647 |
| Talibon bohol | held-out | 140.5 | 31.4 | 22.4% | 8.3 | 518.1 | 95 | 3.2 | 43,342 |
| Zamboanga City | held-out | 1,414.7 | 139.3 | 9.8% | 0.0 | 3,869.7 | 96 | 10.3 | 661,349 |

† OSM exposes only a city node; the analysed boundary is an 8 km proxy circle, so Outside/Excluded are not meaningful.

Table 2. Agreement of the CBD-connected footprint with GHSL references that were never inputs. SMOD-CBD = GHS-SMOD 2020 class ≥ 21 at the cell centroid, restricted to the CBD-connected component; Built-CBD = GHS-BUILT-S 2020 built-up fraction ≥ 0.10, same restriction (a dense-core reference: only the most built cells reach 10% built surface per ~0.8 km² hexagon). Built frac. in / out = mean GHS-BUILT-S built-up fraction of cells inside versus outside the footprint, a cutoff-free contrast. Area-weighted.

| City | Role | Metro km² | SMOD-CBD km² | Precision | Recall | IoU | Core IoU | Envelope IoU | Built-CBD IoU | Built frac. in / out |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Bacolod City | held-out | 187.2 | 284.9 | 0.82 | 0.54 | 0.48 | 0.48 | 0.48 | 0.32 | 0.095 / 0.004 |
| Butuan City | calibration | 80.4 | 111.8 | 0.90 | 0.65 | 0.60 | 0.56 | 0.59 | 0.26 | 0.079 / 0.005 |
| Cagayan de Oro | held-out | 182.0 | 301.4 | 0.91 | 0.55 | 0.52 | 0.52 | 0.55 | 0.38 | 0.114 / 0.005 |
| Cebu City | calibration | 355.0 | 573.1 | 0.96 | 0.60 | 0.58 | 0.57 | 0.61 | 0.53 | 0.149 / 0.005 |
| Davao City | held-out | 353.2 | 777.9 | 0.92 | 0.42 | 0.40 | 0.40 | 0.41 | 0.32 | 0.114 / 0.004 |
| Dumaguete City | held-out | 85.1 | 161.1 | 0.96 | 0.51 | 0.50 | 0.49 | 0.50 | 0.27 | 0.088 / 0.006 |
| Iloilo City | calibration | 261.8 | 461.7 | 0.95 | 0.54 | 0.53 | 0.47 | 0.55 | 0.19 | 0.078 / 0.008 |
| Kalibo | held-out | 100.0 | 279.2 | 0.96 | 0.35 | 0.34 | 0.28 | 0.40 | 0.09 | 0.064 / 0.005 |
| Ormoc City | held-out | 79.5 | 245.4 | 0.93 | 0.30 | 0.29 | 0.24 | 0.34 | 0.11 | 0.057 / 0.006 |
| Puerto Princesa City | calibration | 56.9 | 83.0 | 0.96 | 0.66 | 0.64 | 0.60 | 0.66 | 0.51 | 0.115 / 0.001 |
| San Carlos City | held-out | 23.8 | 70.7 | 0.77 | 0.26 | 0.24 | 0.21 | 0.26 | 0.17 | 0.047 / 0.003 |
| Surigao City | held-out | 51.5 | 86.7 | 0.89 | 0.53 | 0.50 | 0.42 | 0.52 | 0.08 | 0.049 / 0.003 |
| Tacloban City | held-out | 119.3 | 198.6 | 0.85 | 0.51 | 0.47 | 0.39 | 0.52 | 0.18 | 0.067 / 0.005 |
| Tagbilaran City | held-out | 82.4 | 200.7 | 0.95 | 0.39 | 0.38 | 0.36 | 0.50 | 0.19 | 0.074 / 0.009 |
| Tagum City | calibration | 105.1 | 473.5 | 0.94 | 0.21 | 0.21 | 0.20 | 0.21 | 0.26 | 0.076 / 0.012 |
| Talibon bohol | held-out | 31.4 | 116.0 | 0.79 | 0.22 | 0.20 | 0.21 | 0.22 | 0.05 | 0.030 / 0.003 |
| Zamboanga City | held-out | 139.3 | 207.1 | 0.89 | 0.60 | 0.56 | 0.57 | 0.57 | 0.27 | 0.096 / 0.001 |

Table 3. Two tiers and road-based reach. Core = tier 1 (stricter bars, urban-centre density floor, no land connectors) scored against GHS-SMOD class ≥ 23 (semi-dense cluster and denser), CBD-connected. ≤45 / ≤60 min = extent area and population within that free-flow road travel time of the CBD (class speeds, no congestion; a lower bound on door-to-door time).

| City | Extent km² | Core km² | Core pop. | Core P | Core R | Core IoU (SMOD≥23) | Extent ≤45 min km² (pop.) | Extent ≤60 min km² (pop.) | Extent median / p90 min |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Bacolod City | 187.2 | 104.6 | 570,951 | 0.86 | 0.73 | 0.65 | 187.8 (711,504) | 187.8 (711,504) | 13 / 22 |
| Butuan City | 80.4 | 38.6 | 149,594 | 0.83 | 0.75 | 0.65 | 80.5 (193,796) | 80.5 (193,796) | 9 / 17 |
| Cagayan de Oro | 182.0 | 128.4 | 857,266 | 0.88 | 0.75 | 0.68 | 182.5 (923,454) | 182.5 (923,454) | 13 / 28 |
| Cebu City | 355.0 | 292.8 | 2,869,981 | 0.93 | 0.83 | 0.79 | 334.7 (2,863,330) | 347.5 (2,900,546) | 19 / 35 |
| Davao City | 353.2 | 197.2 | 1,341,605 | 0.87 | 0.76 | 0.68 | 340.7 (1,648,616) | 353.1 (1,685,784) | 22 / 39 |
| Dumaguete City | 85.1 | 50.9 | 223,449 | 0.89 | 0.72 | 0.66 | 85.4 (266,938) | 85.4 (266,938) | 9 / 16 |
| Iloilo City | 261.8 | 121.1 | 593,500 | 0.95 | 0.72 | 0.69 | 262.6 (768,092) | 262.6 (768,092) | 17 / 30 |
| Kalibo | 100.0 | 34.2 | 129,499 | 0.48 | 0.50 | 0.32 | 100.3 (216,648) | 100.3 (216,648) | 13 / 23 |
| Ormoc City | 79.5 | 22.5 | 98,018 | 0.75 | 0.75 | 0.60 | 79.7 (189,403) | 79.7 (189,403) | 12 / 21 |
| Puerto Princesa City | 56.9 | 40.7 | 171,191 | 0.87 | 0.71 | 0.64 | 57.1 (187,224) | 57.1 (187,224) | 6 / 11 |
| San Carlos City | 23.8 | 13.5 | 60,171 | 0.53 | 0.90 | 0.50 | 23.8 (70,449) | 23.8 (70,449) | 5 / 11 |
| Surigao City | 51.5 | 20.4 | 105,333 | 0.84 | 0.75 | 0.66 | 51.6 (139,297) | 51.6 (139,297) | 8 / 18 |
| Tacloban City | 119.3 | 58.8 | 263,412 | 0.70 | 0.76 | 0.57 | 117.1 (325,579) | 119.5 (327,338) | 17 / 30 |
| Tagbilaran City | 82.4 | 48.8 | 152,003 | 0.74 | 0.68 | 0.55 | 82.7 (190,432) | 82.7 (190,432) | 10 / 20 |
| Tagum City | 105.1 | 53.8 | 308,834 | 0.72 | 0.82 | 0.63 | 105.2 (382,647) | 105.2 (382,647) | 8 / 18 |
| Talibon bohol | 31.4 | 5.6 | 16,012 | 0.29 | 0.20 | 0.13 | 31.4 (43,342) | 31.4 (43,342) | 6 / 15 |
| Zamboanga City | 139.3 | 86.6 | 590,480 | 0.73 | 0.90 | 0.67 | 139.8 (661,349) | 139.8 (661,349) | 12 / 29 |

Macro averages: calibration: n=5, extent SMOD-CBD IoU 0.51 (P 0.94, R 0.53), Built-CBD IoU 0.35, core SMOD≥23 IoU 0.68 (P 0.86, R 0.77); held-out: n=12, extent SMOD-CBD IoU 0.41 (P 0.89, R 0.43), Built-CBD IoU 0.20, core SMOD≥23 IoU 0.56 (P 0.71, R 0.70).

Extent thresholds (frozen): min_poi_per_cell=3, min_road_km_per_cell=0.75, min_establishment_access_for_road_cell=3.0, min_pop_density_for_road_cell=300, max_travel_time_min=None, bridge_gap=2, connector_gap=2, connector_min_component_cells=12, connector_min_road_km_per_cell=0.4, connector_min_establishment_access=3.0

Core thresholds (frozen): min_poi_per_cell=3, min_road_km_per_cell=1.0, min_pop_density_for_road_cell=1500, connector_gap=0


**Reading the tables.** With declared land denominators the same rule spans
2.4% in Puerto Princesa City and 334.2% in Iloilo City. The area-accounting
columns separate the processes a single ratio conflates. Against the urban-cluster extent, precision leads recall on the held-out cities, so with the density floor the extent is conservative: what it selects is almost always urban-cluster land, and the peri-urban class-21 land it omits is the low-density fringe the floor is designed to exclude. The
core answers the objection that a settled extent adds area faster than people:
it holds 37-98% of each extent's
population on 18-82% of its area.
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
  (Cebu has 12 extent cells on the grid edge);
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
