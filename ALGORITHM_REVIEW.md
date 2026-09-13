# Metro delineation review — updated 2026-09-13 (feature version 2)

The 8 September review found five measurement problems that made the published
point estimates provisional. Feature version 2 (13 September 2026) fixes the
implementation issues, recalibrates the road bar on declared calibration
cities against GHS-SMOD, and rebuilds the frozen 17-city cohort with recorded
input hashes. The per-city numbers now live in generated artifacts, not in
prose: `output/rerun_v2/paper_tables.md` (Tables 1-2), `validation.json`,
`calibration*.json` and `rebuild_log.json`.

The method remains an exploratory **CBD-connected built-up activity
footprint**. It is not a commuting-defined functional urban area
([EU–OECD definition](https://www.oecd.org/en/publications/the-eu-oecd-definition-of-a-functional-urban-area_d58cb34d-en.html)),
and the GHSL agreement reported below validates morphology, not labour-market
integration.

## Status of the 8 September findings

| # | Finding (8 Sep) | Status (13 Sep, v2) |
| --- | --- | --- |
| 1 | Physical road length counted twice on two-way roads (1.92-2.00×) | **Fixed.** Raw layer keeps `u,v,key,osmid,oneway`; `features.physical_roads` collapses reciprocal edges by normalized geometry; `road_density_km` is physical, `road_density_km_directed` retained. Measured inflation 1.92-1.99× across the cohort (see `rebuild_log.json`). |
| 2 | Boundary materially sensitive to OSM bars; thresholds entangled with the inflated measure | **Recalibrated and frozen.** Road bar 1.0 km physical (was 4.0 directed), connector bar 0.5 km, chosen on the five calibration cities only (Cebu, Iloilo, Puerto Princesa, Butuan, Tagum). Mean IoU vs CBD-connected GHS-SMOD is flat (0.55) for 0.5-1.25 km and falls monotonically above 1.5 km; the POI bar changes IoU by < 0.01. Stable core / envelope are exported for every city (`sc`/`se` cell flags, manifest fields). |
| 3 | Population agreement is not independent validation | **Addressed by external references.** GHS-SMOD (official DEGURBA grid) and GHS-BUILT-S (remote-sensing built-up surface) are aggregated to the same cells and used only to score the final footprint. SMOD shares the DEGURBA concept with the WorldPop branch; BUILT-S is the more independent reference. Both are reported. |
| 4 | OR rule cannot veto OSM-only false positives | **Open, now measurable.** Precision against the GHSL references is reported per city; Talibon-type cases are visible as low recall-side reference area rather than hidden. |
| 5 | Study edge, seed, source geometry | **Partly addressed.** `n_metro_edge` still flags clipping; CBD seeds are constrained to the core boundary; boundary provenance (`boundary_source`) and PSA land denominators are exported. Larger envelopes remain future work. |
| A1 | Administrative denominators not comparable land areas (audit §4) | **Fixed.** `reference_data/psa_city_land_area_2013.csv` supplies declared land areas; ratios use them; the OSM polygon is reported separately; area outside the boundary and administrative land excluded are reported as two numbers. |
| A3 | Cached features could override current method/raw inputs (Surigao stale) | **Fixed.** `feature_fingerprint` hashes feature config + raw layer files; mismatches rebuild from cached layers. |
| A6 | Fractional raster-window misalignment | **Fixed.** `population.aligned_window` snaps windows to whole pixels (population cache v2); the calibrated night-light path uses the same helper. Regression test asserts bbox-independence. |
| A7 | POI category rows counted as establishments | **Fixed.** One row per OSM element with a primary (highest-weight) category; legacy layers fall back to exact-point deduplication and are labelled `geometry_fallback`. |

## Calibration protocol (what was and was not tuned)

1. Rebuild the 17-city cohort's OSM layers and features at v2
   (`scripts/rebuild_cohort.py`; SHA-256 of every layer recorded).
2. Declare the reference before looking at any score: GHS-SMOD 2020 class
   ≥ 21 at the cell centroid, restricted to the component connected to the
   detected CBD with the same lattice/water-bridge rule as the delineation.
   Secondary: GHS-BUILT-S 2020 built-up fraction ≥ 0.10, same restriction.
3. Score a declared grid (POI ∈ {2,3,4}; road ∈ {0.25 … 4.0} km) on the five
   calibration cities only (`validate_ghsl.py --calibrate`). Choose the centre
   of the stable plateau, not the sharp optimum.
4. Freeze the bars in `config.yaml`, export, then score the 12 held-out
   cities once (`validate_ghsl.py`). Report per-city and macro metrics.

Not tuned: the establishment-access guard (3.0), the population-centre
thresholds (DEGURBA), water-bridge and connector geometry rules, the CBD
detector, and the GHSL reference cutoffs.

## Two-tier product, density floor and travel time (13 September, later the same day)

Reviewing the v2 numbers showed the calibrated extent adding area faster than
people (marginal density of the added land 290-660 persons/km² in Cebu, Davao,
Iloilo and Tagbilaran): calibrating to SMOD class ≥ 21 pulls the road bar down
until barangay road grids in farmland qualify. Three changes, all declared
before rescoring:

1. **Density floor on road-only cells.** A cell that qualifies only through
   roads must also reach 300 persons/km² (WorldPop; the DEGURBA urban-cluster
   floor). This is a declared constant, not tuned. Cebu's extent fell from
   629 to 354 km² while keeping 2.93 of 3.09 million people.
2. **Two tiers.** The extent (tier 2) is as before with the floor. The core
   (tier 1) applies the same rule inside the extent with a 1,500 persons/km²
   floor (the DEGURBA urban-centre value), no land connectors, scored against
   SMOD class ≥ 23. Core calibration is flat (IoU 0.66-0.68 for POI bars 3-8
   and road bars 0.5-3 km): the floor and urban-centre membership define the
   core, so the bars were frozen at the extent's POI bar and 1.0 km.
3. **Road travel time to the CBD** (`src/metro/traveltime.py`): inbound
   Dijkstra on the directed OSM drive graph at free-flow class speeds, cached
   per grid, exported per cell (`tt`) and summarised as 30/45/60-minute reach.
   Philippine commuting is road-based, so this is the functional proxy; it
   ignores congestion, waiting and ferries and is a lower bound. An optional
   cut (`metro.max_travel_time_min`) exists and is off.

**Disclosure.** The extent bar was re-frozen (1.0 → 0.75 km, the centre of the
new plateau with the floor active) using the five calibration cities only,
and the twelve held-out cities were then scored a second time. They had
already been scored once under the pre-floor rule, so the held-out set is no
longer strictly untouched by the study: the floor and the tiers were motivated
by a domain argument about marginal density, not by held-out scores, and no
threshold was chosen on held-out cities. A third scoring of the same cities
should not be reported as held-out.

## Priority findings (8 September 2026, pre-v2; retained for the record)

### 1. Physical road length is counted twice on most two-way roads

`data._fetch_roads()` exports directed drivable graph edges. Reverse-direction
edges remain in the GeoDataFrame, and `features._road_density()` sums every
edge after clipping. Comparing normalized geometry shows total length is
**1.92× unique geometry in Cebu, 1.98× in Butuan, and 1.94× in Iloilo**.
This affects road eligibility, connector support, the CBD and relative scores.
The current 4 km/cell setting is therefore approximately directed-edge km,
not 4 km of unique physical roadway.

This is a known systematic measurement error in the published point estimates,
not merely a future refinement. The present thresholds are calibrated to the
inflated legacy measure, so the results are explicitly provisional.

Fix sequence:

1. Preserve OSM edge identity (`u`, `v`, `key`, `osmid`, `oneway`) and collapse
   only reciprocal edges with the same normalized geometry. Do not merge
   geometrically distinct parallel carriageways.
2. Version the road-feature cache and compute legacy directed length and unique
   physical length side by side for a full transition audit.
3. Tune the physical-road and POI bars on calibration cities against external
   GHSL/PSA labels, then freeze them before evaluating held-out cities. Do not
   choose thresholds that merely reproduce the old footprints.
4. Rerun every city and publish before/after areas, threshold settings, and
   changes to the contraction/expansion anchors.

Simply changing 4 km to 2 km is not sufficient: one-way streets, divided
carriageways, geometry segmentation, and city-specific network composition keep
the correction from being exactly one half in every cell.

### 2. The boundary is materially sensitive to its OSM bars

The original headline stress test changes both POI and road thresholds
together, keeping population thresholds and connectivity rules fixed:

- Base: 3 POI rows or 4 road km/cell with establishment corroboration.
- Looser: 2 POI rows / 3 road km/cell.
- Stricter: 4 POI rows / 5 road km/cell.

For the original 17-city set, Cebu changes **+23.5% / −15.9%**, Iloilo
**+49.1% / −25.8%**, Tagbilaran **+81.4% / −49.7%**, and Talibon
**+59.4% / −69.6%**. These are changes in summed H3 metro area, not estimation
errors or calibrated confidence intervals. The changes to two bars are
substantial, so this is a stress test rather than a tiny-perturbation test.
The second extension reinforces this concern: Tandag changes **+100% / −95.7%**
and Tacurong **+124.6% / −29.4%**. Cauayan was removed from the published app
because it had no qualifying population urban centre and was highly
threshold-sensitive.

The expanded one-parameter audit shows that the road bar drives most of the
instability in the four original review cities:

| City | POI only, loose / strict | Road only, loose / strict | Stable core / base | Total fringe / base |
| --- | ---: | ---: | ---: | ---: |
| Cebu | +3.4% / -3.4% | +22.2% / -14.9% | 84.1% | 39.4% |
| Iloilo | +3.7% / -0.4% | +48.7% / -25.8% | 74.2% | 74.9% |
| Tagbilaran | +23.5% / -3.3% | +75.9% / -49.7% | 50.3% | 132.8% |
| Talibon | +7.3% / 0.0% | +58.0% / -46.4% | 30.4% | 129.0% |

“Total fringe / base” can exceed 100% because it includes both base cells lost
under stricter settings and possible expansion under looser settings. This
decomposition also makes the unresolved road-length measurement especially
important: road deduplication and threshold calibration are the same priority,
not independent cleanup tasks.

`scripts/audit_metros.py` now reports a nine-run threshold grid: each POI and
road bar is varied separately and jointly by ±1. Its **stable core** is the
intersection of all nine footprints; its **sensitivity envelope** is their
union; and the **sensitivity fringe** is envelope minus core. It also reports
the base cells lost under stricter settings separately from possible expansion
under looser settings. These are robustness summaries, not probability or
confidence intervals.

Next: add the stable-core/base/fringe areas to the results table, calibrate the
bars against withheld cities, and repeat at multiple H3 resolutions. Raw
per-cell counts and road lengths do not transfer unchanged across resolutions.

### 3. Agreement with population is no longer independent validation

Cebu's 0.68 OSM-only IoU was an independent signal comparison. Once urban
eligibility includes the same population centres, the rise to 0.75 combined
IoU is expected by construction; it is not an out-of-sample accuracy gain.
Likewise, the correct metro/admin ratio spread is a sanity check, not ground
truth. Seek independent built-up or PSA urban-area labels, followed by commuting
or travel-time evidence, and hold out entire cities during tuning.

The H3 classifier is an adaptation of DEGURBA thresholds; the
[reference approach uses a 1 km grid](https://publications.jrc.ec.europa.eu/repository/handle/JRC109075).
Its connectivity and hole-filling rules are not identical to the official grid
method. WorldPop 2020 and GIBS 2016 also describe different dates.

### 4. OR eligibility cannot reject OSM-only false positives

Talibon and Tandag remain OSM-supported without a qualifying ≥50k
population centre. That could represent a town's useful activity footprint,
but it does not establish metropolitan status. Similar disagreements in city
fringes deserve inspection. A 90th-percentile night-brightness cut would not solve this: it
always selects a share of each study area, and GIBS is not calibrated radiance.

Next: distinguish centre qualification from footprint delineation. Evaluate
built-up surface as corroboration for uncertain fringes; keep calibrated lights
optional until product-specific thresholds have been validated.

## External-validation protocol

Use external data to test the output rather than another input signal:

1. **Built-up benchmark:** aggregate the 2020
   [GHS-BUILT-S R2023A built-up surface](https://human-settlement.emergency.copernicus.eu/ghs_buS2023.php)
   to the same H3 cells. Pre-register the reference rule, then report
   area-weighted precision, recall, IoU and omission/commission area for the
   base footprint, stable core and sensitivity envelope.
2. **Philippine benchmark:** spatially join the
   [PSA 2020 urban/rural barangay classification](https://psa.gov.ph/content/urban-population-philippines-2020-census-population-and-housing).
   Report both area-weighted and population-weighted agreement, because
   barangays are coarser than H3 cells and are not exact built-up boundaries.
3. **Hold out whole cities:** calibrate POI/physical-road thresholds on cities
   spanning dense conurbations, compact regional centres and large rural
   chartered jurisdictions. Freeze the parameters, then report macro-averaged
   metrics on untouched cities, including Tagbilaran.
4. **Blind fringe review:** for Cebu, Puerto Princesa and Tagbilaran/Iloilo,
   sample cells from stable core, base-only fringe, possible expansion and
   nearby rejected land. Have reviewers classify recent satellite imagery
   without seeing the model label; publish the sample and disagreement rate.
5. **Functional validation:** reserve the term *functional urban area* for a
   later comparison with commuting, origin-destination, or defensible mobility
   evidence. Built-up agreement alone validates morphology, not labour-market
   integration.

Do not tune the GHSL built-up cutoff and the metro thresholds on the same held-
out cities. Publish per-city metrics as well as the average so performance on a
large city cannot hide a failure on a small, sensitive city.

### 5. Check the study edge, seed and source geometry

The original-city audit finds **11 Cebu metro cells on the outer study-grid
edge**. The extensions find **54 for Metro Manila**, **17 for San Fernando,
Pampanga**, and **7 for Dagupan**. This flags possible clipping; it does not prove
how far the metro should extend. A 12 km envelope should be tested against a
larger envelope using the same criterion. Do not interpret an envelope edge as
a natural urban boundary.

The current CBD detector actually combines **80% ranked road density and 20%
ranked POI density**, then smooths over two H3 rings. Candidate cells now stay
inside the core-city boundary; this fixes the neighbouring-centre failure the
audit exposed for San Fernando. Earlier POI-peak descriptions overstated the
POI role. Eligibility is absolute, but seed selection still uses ranks, and a
polycentric urban region may eventually need multiple seed candidates.

POI counts are category rows, not guaranteed distinct establishments: one OSM
feature may match several categories, and the export discards original OSM IDs.
Preserve IDs and count distinct features for the absolute bar while retaining
category weights for accessibility. Population classification also occurs
after the OSM-derived land mask, so excluded land cannot be recovered by it.

OSM boundaries are not always official land-area denominators. Metro Manila's
relation contains offshore water; Surigao uses a point buffer. Compare ratios
only after inspecting that source geometry and its provenance.

## Reproduce the diagnostics

```bash
python scripts/audit_metros.py --output-json /tmp/metro-audit.json
python scripts/prototype_population.py --output-json /tmp/metro-population.json
```

The audit does not rewrite features or exports. It may fill raster aggregate
caches through the normal pipeline. Edge contact, signal disagreement,
stable-core/fringe membership and threshold response are review signals, not
automatic correctness judgments.
