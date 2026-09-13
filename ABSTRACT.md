# Metro-Mapping — Extended abstract (version 0.2, 2026-09-13)

**Open-data delineation of CBD-connected built-up activity footprints for
Philippine cities**

Every number in this document is generated from run artifacts in
`output/rerun_v2/` (`paper_tables.json`, `validation.json`, `calibration*.json`,
`rebuild_log.json`). Regenerate with `scripts/build_paper_tables.py`; the PDF
(`scripts/build_abstract_pdf.py`) reads the same file. Do not hand-edit numbers.

## Abstract

Outside Metro Manila, Philippine metropolitan labels are widely used but lack a
consistent, reproducible boundary, and administrative limits are poor proxies
in both directions: several chartered cities hold enormous, largely rural
jurisdictions, while others end mid-conurbation. We present an open-data method
for delineating a **CBD-connected built-up activity footprint** around a core
city. A city boundary plus 12 km buffer is tiled with H3 resolution-8 cells.
OpenStreetMap supplies distinct establishments, physical (direction-
deduplicated) road length and water; WorldPop 2020 supplies population. A cell
is urban on an absolute bar: at least 3 establishments,
or at least 1.0 km of physical road corroborated by
establishment access ≥ 3.0, or
membership in a population centre adapted from Degree of Urbanisation
thresholds. The footprint is the qualifying component connected to an
automatically detected central business district, with limited water bridging
and separately flagged land connectors. The road bar was calibrated on five
declared cities against the GHS-SMOD 2020 grid and frozen; twelve held-out
cities were then scored once. Held-out macro IoU against the CBD-connected SMOD
urban extent is 0.49 (precision
0.66, recall 0.65).
Against a dense-core reference from GHS-BUILT-S (built-up fraction ≥ 0.10) IoU
is 0.10 with recall 1.00; the cutoff-free contrast
is a mean built-up fraction of 0.016-0.089 inside the
footprint versus 0.000-0.011 outside. Using declared PSA
land areas as denominators, the same rule yields 3.5% of Puerto Princesa City's land
and 885.8% of Tagbilaran City's, and every footprint is reported with a stable
core (55-96% of base area) and a sensitivity fringe
under a nine-run threshold ensemble. The output is a morphological footprint,
not a commuting-defined functional urban area.

**Keywords:** urban extent delineation; built-up footprint; Philippines;
OpenStreetMap; WorldPop; GHSL; Degree of Urbanisation; H3; reproducible
geospatial analysis.

**Interpretation boundary.** In the EU-OECD definition a functional urban area
includes a city and its commuting zone. No commuting data are used here, so the
footprint is a morphological base layer for later commute-shed work, not a
functional boundary. Agreement with GHSL validates morphology only.

## 1. Problem and contribution

Philippine city jurisdictions mix very different territorial forms. Puerto
Princesa City has 2,381 km² of
declared land and Zamboanga City 1,415 km²,
much of it rural; Iloilo City has 78 km²
and is continuously urbanised beyond its line. A boundary-keyed estimate
therefore overstates one urban system and truncates another. Metro-Mapping
applies one transparent rule everywhere: absolute urban evidence, land-aware
connectivity, and a CBD-connected component rather than a city-relative
percentile cut.

The contribution is methodological and operational:

1. an absolute-bar, CBD-connected delineation on an H3 lattice with explicit
   water bridging and flagged land connectors for an archipelagic country;
2. measurement corrections that matter for any OSM-based density rule:
   physical rather than directed road length (directed length was
   1.92-2.00× physical length in the cohort) and distinct
   rather than category-row establishments;
3. a calibrate-on-declared-cities, freeze, then score-held-out-cities protocol
   against GHSL references that were never inputs;
4. a stable-core / sensitivity-fringe representation of every footprint, and
   area accounting that separates "grew beyond the line" from "shrank inside
   it".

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
| Urban bar | ≥ 3 distinct establishments; or ≥ 1.0 km physical road with establishment access ≥ 3.0; or membership in a population urban centre (≥ 1,500 persons/km², ≥ 50,000 people; an H3 adaptation of DEGURBA). |
| Metro component | Urban cells connected to the CBD on the H3 graph; water gaps of up to 2 rings may be bridged; supported land connectors (≥ 0.5 km road, access ≥ 3.0) may attach clusters of ≥ 12 cells and stay separately flagged. |
| Robustness | Nine-run ensemble (POI bar ±1, road bar ±0.5 km): stable core = intersection, envelope = union, fringe = envelope minus core. |
| Denominators | Declared PSA 2013 land areas; the OSM polygon (which can include water) is reported separately, as are area outside the boundary and administrative geometry excluded. |
| Provenance | Feature tables carry a fingerprint of the feature configuration and raw layer files; stale tables are rebuilt, never reused. Layer SHA-256 values are logged per city. |

## 4. Calibration and held-out validation protocol

Two GHSL products were aggregated to the same cells and used only to score the
final connected footprint:

- **GHS-SMOD 2020** (1 km, the official Degree of Urbanisation grid): class ≥ 21
  sampled at the cell centroid. Shares the DEGURBA concept with the WorldPop
  branch of the eligibility rule, but is a different population product.
- **GHS-BUILT-S 2020** (100 m built-up surface): summed to a per-cell built-up
  fraction, cutoff 0.10. Remote-sensing based and therefore the more
  independent reference; at this cutoff it is a dense-core reference.

Each reference is restricted to the component connected to the detected CBD
with the same lattice rule, so a CBD-connected footprint is compared with a
CBD-connected reference. The road bar was chosen on the five calibration cities
(Cebu, Iloilo, Puerto Princesa, Butuan, Tagum) over a declared grid (POI ∈
{2,3,4}, road ∈ {0.25 … 4.0} km): mean IoU against SMOD-CBD is flat (0.55) for
0.5-1.25 km and falls monotonically above 1.5 km; the POI bar moves IoU by
< 0.01. The plateau centre, 1.0 km, was frozen before the twelve held-out
cities were scored once. Not tuned: the establishment-access guard, DEGURBA
thresholds, bridge and connector rules, the CBD detector, and the reference
cutoffs.

## 5. Results for the frozen 17-city cohort

Table 1. Administrative land, delineated footprint and robustness (feature version 2, H3 res 8, 12 km envelope). PSA land = declared 2013 land area; Outside = selected area beyond the OSM administrative geometry; Excluded = OSM administrative geometry inside the analysed grid that the footprint leaves out (can exceed PSA land where the OSM relation includes water or the reachability grid retains near-shore cells); Core = share of the footprint selected under all nine POI/road settings.

| City | Role | PSA land km² | Metro km² | Metro / PSA land | Outside km² | Excluded km² | Core % | Fringe km² | Metro pop. (2020) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Bacolod City | held-out | 160.7 | 326.3 | 203.0% | 181.9 | 167.9 | 96 | 34.7 | 740,150 |
| Butuan City | calibration | 816.6 | 189.5 | 23.2% | 33.3 | 482.9 | 83 | 63.3 | 244,105 |
| Cagayan de Oro | held-out | 412.8 | 289.1 | 70.0% | 116.5 | 358.3 | 89 | 57.9 | 943,992 |
| Cebu City | calibration | 315.0 | 629.2 | 199.7% | 461.2 | 138.1 | 74 | 264.6 | 3,092,207 |
| Davao City | held-out | 2,443.6 | 854.4 | 35.0% | 225.0 | 1,861.1 | 88 | 137.2 | 1,852,229 |
| Dumaguete City | held-out | 33.6 | 209.8 | 624.0% | 174.8 | 67.9 | 72 | 87.7 | 291,168 |
| Iloilo City | calibration | 78.3 | 375.7 | 479.6% | 301.4 | 31.8 | 83 | 103.4 | 771,645 |
| Kalibo | held-out | 50.8 | 246.5 | 485.7% | 211.9 | 253.6 | 86 | 53.6 | 267,132 |
| Ormoc City | held-out | 613.6 | 174.1 | 28.4% | 26.8 | 386.3 | 71 | 83.7 | 218,430 |
| Puerto Princesa City | calibration | 2,381.0 | 82.7 | 3.5% | 0.0 | 4,746.6 | 90 | 17.8 | 194,430 |
| San Carlos City | held-out | 451.5 | 42.8 | 9.5% | 4.0 | 621.5 | 67 | 20.7 | 69,863 |
| Surigao City † | held-out | 173.9 | 77.6 | 44.6% | 17.5 | 132.7 | 55 | 53.2 | 147,079 |
| Tacloban City | held-out | 201.7 | 221.5 | 109.8% | 165.4 | 96.7 | 67 | 149.3 | 356,261 |
| Tagbilaran City | held-out | 36.5 | 323.3 | 885.8% | 290.8 | 20.7 | 80 | 107.6 | 241,944 |
| Tagum City | calibration | 195.8 | 370.4 | 189.2% | 240.7 | 117.1 | 84 | 93.6 | 471,617 |
| Talibon bohol | held-out | 140.5 | 91.6 | 65.2% | 50.5 | 500.1 | 81 | 28.2 | 59,061 |
| Zamboanga City | held-out | 1,414.7 | 199.9 | 14.1% | 0.0 | 3,809.2 | 81 | 60.0 | 671,408 |

† OSM exposes only a city node; the analysed boundary is an 8 km proxy circle, so Outside/Excluded are not meaningful.

Table 2. Agreement of the CBD-connected footprint with GHSL references that were never inputs. SMOD-CBD = GHS-SMOD 2020 class ≥ 21 at the cell centroid, restricted to the CBD-connected component; Built-CBD = GHS-BUILT-S 2020 built-up fraction ≥ 0.10, same restriction (a dense-core reference: only the most built cells reach 10% built surface per ~0.8 km² hexagon). Built frac. in / out = mean GHS-BUILT-S built-up fraction of cells inside versus outside the footprint, a cutoff-free contrast. Area-weighted.

| City | Role | Metro km² | SMOD-CBD km² | Precision | Recall | IoU | Core IoU | Envelope IoU | Built-CBD IoU | Built frac. in / out |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Bacolod City | held-out | 326.3 | 284.9 | 0.53 | 0.60 | 0.39 | 0.40 | 0.38 | 0.18 | 0.057 / 0.004 |
| Butuan City | calibration | 189.5 | 111.8 | 0.50 | 0.85 | 0.46 | 0.47 | 0.44 | 0.11 | 0.044 / 0.004 |
| Cagayan de Oro | held-out | 289.1 | 301.4 | 0.71 | 0.68 | 0.53 | 0.55 | 0.52 | 0.24 | 0.076 / 0.005 |
| Cebu City | calibration | 629.2 | 573.1 | 0.75 | 0.83 | 0.65 | 0.67 | 0.63 | 0.30 | 0.089 / 0.002 |
| Davao City | held-out | 854.4 | 777.9 | 0.69 | 0.76 | 0.56 | 0.56 | 0.57 | 0.13 | 0.055 / 0.003 |
| Dumaguete City | held-out | 209.8 | 161.1 | 0.66 | 0.86 | 0.59 | 0.61 | 0.57 | 0.11 | 0.042 / 0.003 |
| Iloilo City | calibration | 375.7 | 461.7 | 0.87 | 0.71 | 0.64 | 0.58 | 0.68 | 0.13 | 0.057 / 0.008 |
| Kalibo | held-out | 246.5 | 279.2 | 0.84 | 0.75 | 0.66 | 0.62 | 0.68 | 0.03 | 0.036 / 0.002 |
| Ormoc City | held-out | 174.1 | 245.4 | 0.71 | 0.51 | 0.42 | 0.33 | 0.46 | 0.05 | 0.034 / 0.005 |
| Puerto Princesa City | calibration | 82.7 | 83.0 | 0.83 | 0.83 | 0.71 | 0.73 | 0.72 | 0.35 | 0.087 / 0.000 |
| San Carlos City | held-out | 42.8 | 70.7 | 0.56 | 0.34 | 0.27 | 0.21 | 0.28 | 0.09 | 0.027 / 0.003 |
| Surigao City | held-out | 77.6 | 86.7 | 0.69 | 0.62 | 0.49 | 0.42 | 0.50 | 0.05 | 0.036 / 0.003 |
| Tacloban City | held-out | 221.5 | 198.6 | 0.61 | 0.69 | 0.48 | 0.50 | 0.46 | 0.09 | 0.043 / 0.004 |
| Tagbilaran City | held-out | 323.3 | 200.7 | 0.50 | 0.81 | 0.45 | 0.46 | 0.44 | 0.05 | 0.028 / 0.005 |
| Tagum City | calibration | 370.4 | 473.5 | 0.52 | 0.41 | 0.29 | 0.29 | 0.29 | 0.07 | 0.031 / 0.011 |
| Talibon bohol | held-out | 91.6 | 116.0 | 0.69 | 0.55 | 0.44 | 0.41 | 0.47 | 0.02 | 0.016 / 0.003 |
| Zamboanga City | held-out | 199.9 | 207.1 | 0.72 | 0.69 | 0.54 | 0.57 | 0.52 | 0.19 | 0.069 / 0.001 |

Macro averages: calibration: n=5, SMOD-CBD IoU 0.55 (P 0.70, R 0.73), Built-CBD IoU 0.19; held-out: n=12, SMOD-CBD IoU 0.49 (P 0.66, R 0.65), Built-CBD IoU 0.10.

Thresholds (frozen): min_poi_per_cell=3, min_road_km_per_cell=1.0, min_establishment_access_for_road_cell=3.0, bridge_gap=2, connector_gap=2, connector_min_component_cells=12, connector_min_road_km_per_cell=0.5, connector_min_establishment_access=3.0


**Reading the tables.** With declared land denominators the same rule spans
3.5% in Puerto Princesa City and 885.8% in Tagbilaran City. The two area-accounting
columns separate the processes a single ratio conflates: Butuan's footprint is
a quarter of its declared land yet 33 km²
of it lies outside the city line. Precision and recall against SMOD-CBD are
balanced on the held-out cities, so the calibrated footprint neither
systematically over- nor under-reaches the DEGURBA urban-cluster extent; the
weakest rows (San Carlos, Tagum, Bacolod) are individually recall- or
precision-limited and are reported as such. Because the calibration target
includes peri-urban class-21 land, the footprint is a settled, CBD-connected
extent rather than a dense core, and the ratios are larger than under the
earlier uncalibrated directed-road bar. Per-city rows matter more than the
averages; a large city cannot hide a weak small one.

## 6. Limitations and research agenda

- **Mapping completeness.** OSM establishment coverage varies by city; the OR
  rule cannot veto an OSM-only false positive. Table 2 precision is the check.
- **Reference validity.** SMOD is a modelled 1 km product sampled at
  centroids; BUILT-S is a 2020 composite. Agreement measures morphology under
  declared cutoffs, not truth. A blinded imagery interpretation of fringe
  cells (150-300 cells across three contrasting cities) remains to be done.
- **Envelope and geometry.** The 12 km envelope can clip large conurbations
  (Cebu has 14 footprint cells on the grid edge);
  OSM boundaries may include water; Surigao uses a proxy circle.
- **Functional interpretation.** Density and establishments do not measure
  commuting. Travel-time and flow evidence are required before any
  functional-urban-area claim.
- **Scope.** Cell-level land valuation and transit-accessibility analyses are
  outside this work. The repository's commercial land-price model is an
  unrelated experiment (38 asking-price observations) and is not reported here.

## 7. Reproducibility

```bash
python scripts/rebuild_cohort.py --output-json output/rerun_v2/rebuild_log.json
python scripts/validate_ghsl.py --calibrate --output-json output/rerun_v2/calibration.json
python scripts/export_webapp.py --places <cohort places>
python scripts/validate_ghsl.py --output-json output/rerun_v2/validation.json --output-md output/rerun_v2/validation.md
python scripts/build_paper_tables.py
python scripts/build_abstract_figures.py && python scripts/build_abstract_pdf.py
```

Inputs: OSM via OSMnx (layers refetched 2026-09-13, SHA-256 in
`rebuild_log.json`), WorldPop 2020, GHS-SMOD R2023A V2, GHS-BUILT-S R2023A
100 m tiles R8_C30, R8_C31, R9_C31, PSA 2013 land areas. Full reference list:
see the PDF (`output/pdf/metro_mapping_extended_abstract.pdf`).
