# Metro-Mapping

Metro-Mapping is a Python geospatial pipeline and static MapLibre web app that
**delineates the functional metropolitan area of a Philippine city** from open
data, on an H3 hex grid.

Outside Metro Manila, PH metro areas have no statutory boundary, and city
administrative limits are a poor stand-in in both directions: Puerto Princesa
and Zamboanga City hold huge, largely rural jurisdictions, while Iloilo City is
small and heavily conurbated with its neighbours. The pipeline fetches
city-scale OpenStreetMap data, tiles the study region into H3 cells, marks
cells urban on an **absolute** bar (establishments, or a corroborated dense road
grid — never a percentile of the city's own distribution), and keeps the cells
**contiguously connected to the detected CBD**, bridging short water gaps. The
result is a reproducible built-up footprint meant as a base layer for
commute-shed and travel-demand estimation, infrastructure planning, and market
sizing. See [`ABSTRACT.md`](ABSTRACT.md) for the method and results summary.

> **Land valuation is deferred to a future project.** Usable PH transaction data
> is scarce and asking-price listings are thin, so the peso-per-square-metre
> work in this repo (`pricing.py`, `train_price_model.py`, `economics.py`) is
> retained as a documented **experiment, not a headline result**. The
> interpretable relative accessibility index remains useful for ranking cells;
> treat absolute peso figures as indicative only.

## What It Does

- Builds an H3 grid over a city boundary plus configurable buffer.
- Fetches OpenStreetMap boundary, points of interest, roads, and water polygons
  with OSMnx.
- Detects downtown/CBD from a two-ring smoothed mix of ranked road density
  (80%) and ranked POI density (20%), unless manually pinned in `config.yaml`.
- Computes per-cell spatial features:
  - distance to CBD
  - distance to nearest major road
  - POI count and weighted POI density
  - road density
  - establishment gravity access
- Drops mapped water and likely open-sea cells with a reachability rule.
- Sums WorldPop 2020 population counts per cell and classifies DEGURBA-inspired
  urban centres on the H3 lattice. Urban eligibility is OSM activity **OR** a
  population centre, followed by the same CBD connectivity rule.
- Attaches source-labelled mean night-light intensity. Relative NASA GIBS
  imagery is diagnostic only; an optional calibrated VIIRS threshold can
  corroborate dense road cells.
- Computes an interpretable land-value proxy from normalized accessibility
  components.
- Attaches metro bank deposits (PDIC/BSP), 2024 city population (PSA), and
  optional city local-tax receipts (BLGF) as area-level model features.
- Trains a commercial vacant-land market-baseline `PHP/m²` model from
  source-linked asking prices, holding out whole cities during validation and
  persisting model diagnostics.
- Allocates relative cell value in proportion to `score × cell area`, and uses
  the area-normalized score as the within-city price multiplier while
  preserving the ML market baseline as the area-weighted average price.
- Delineates the metro area as the contiguous built-up H3 component connected
  to downtown.
- Exports a static web app dataset with live browser-side weight sliders.
- Exports excluded water/open-sea cells so the web map can fill visual holes
  with a toggleable water layer.

If OSM is unavailable, the CLI pipeline can fall back to a synthetic radial city
so the rest of the pipeline and app still run end to end.

## Repository Layout

```text
config.yaml               Main city, grid, OSM, water, model, and path settings.
requirements.txt          Python dependencies.

scripts/
  build_dataset.py        Build feature parquet plus context outputs.
  build_economic_reference.py  Join bank, population, and optional BLGF data.
  import_land_prices.py   Optional future cell-level listing import path.
  train_price_model.py    Train the economic market-baseline model.
  train_landvalue_weights.py  Train constrained spatial-index weights.
  export_webapp.py        Export compact GeoJSON/JSON for the web app.

src/metro/
  config.py               YAML loader and Config helper.
  data.py                 OSM fetch/cache layer plus synthetic fallback.
  grid.py                 H3 v3/v4-compatible helpers.
  features.py             Cell feature engineering and water masking.
  landvalue.py            Land-value index and metro delineation.
  economics.py            Area-level economic matching and derived features.
  pricing.py              Listing validation, grouped training, and prediction.
  weight_training.py      Positive spatial-weight fitting and validation.
  mapviz.py               Folium map and metro polygon GeoJSON export.
  pipeline.py             End-to-end orchestration and cache paths.

webapp/
  index.html              Static app shell.
  app.js                  MapLibre UI, live weighting, city build flow.
  style.css               App styling.
  serve.py                Static server plus /api/build SSE endpoint.
  serve.sh                Convenience launcher, defaulting to port 8010.
  data/                   Generated cells, water, metro, POI, and manifest
                          exports; gitignored except .gitkeep.

data/                     Generated OSM cache, feature parquet, maps, and polygons;
                          gitignored except .gitkeep.
reference_data/           Source-linked PSA and commercial-land observations.
```

## Setup

Use a virtual environment if possible:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

The pipeline needs network access for first-time real OSM builds. Re-runs use
the cache under `data/osm_cache/` when possible.

## Build A Dataset

Build the configured city from `config.yaml`:

```bash
python scripts/build_dataset.py
```

Build a specific city:

```bash
python scripts/build_dataset.py --place "Davao City, Philippines"
```

Force a fresh OSM/feature rebuild:

```bash
python scripts/build_dataset.py --rebuild
```

Run an offline synthetic demo:

```bash
python scripts/build_dataset.py --synthetic
```

`build_dataset.py` writes:

- feature parquet: `data/<city>_features_res<res>_<buffer>km.parquet`
- metro polygon: `data/<city>_metro_res<res>.geojson`
- folium context map: `data/<city>_context_map_res<res>.html`

## Build Economic Features And The Peso Model

Build the economic reference from the supplied bank-deposit project:

```bash
python scripts/build_economic_reference.py \
  --bank-project /Users/andrewyu/prog/analytics/ph-bank-deposits
```

This writes `data/economic_features.csv`. Known core cities use the sibling
project's metro aggregate; other covered places retain their city-level bank
figure. The included main-metro population seed contains source-linked rows
from the PSA 2024 POPCEN city table. To add
fiscal data, pass `--fiscal-csv` with canonical BLGF columns:
`core_city`, `local_tax_revenue_php`, and optionally
`real_property_tax_php`, `business_tax_php`, `fiscal_year`, `fiscal_source`.
BLGF local receipts are used instead of BIR revenue-district collections
because revenue-district boundaries do not consistently equal LGU boundaries.

The tracked `reference_data/commercial_land_market_observations.json` contains
38 source-linked commercial vacant-land asking-price observations across ten
cities. Improved properties and residential/subdivision lots are rejected by
the normalization path. Train:

```bash
python scripts/train_price_model.py
```

The default guard requires at least 15 market observations across ten cities.
Extra-trees hyperparameters are selected inside each held-out-city
fold (nested grouped validation). The artifact and readable diagnostics are
written to `data/models/land_price_model.{joblib,json}`. `--allow-small-sample`
exists only for pipeline testing; a random listing-row score is not
decision-grade. An optional future coordinate-rich path remains available via
`commercial_land_price_listings_template.csv` and `import_land_prices.py`.

`reference_data/commercial_land_top_market_anchors.json` is a separate,
deduplicated
listing table for cities with a sufficiently deep prime-area sample. It does
not add repeated rows to or distort the cross-city ML fit. Instead, its robust
local median is placed at the configured top score quantile, then the
land-value index is applied across metro cells with a damped elasticity. The
included 26 prime-area observations qualify seven locally anchored metros.
For a metro without local listings, the three closest anchored cities in log
bank-deposits-per-analyzed-land-cell space become donors. Each donor anchor is
scaled by the target/donor deposit-per-cell ratio and similarity-weighted. A
city remains unpriced only when it has no functional metro cells or no matched
bank-deposit amount. The local-anchor interval estimates uncertainty in the
median anchor, not the full dispersion of parcel prices.

Train the interpretable spatial-index weights separately:

```bash
python scripts/train_landvalue_weights.py
```

The tracked `commercial_land_spatial_markets.geojson` matches source-backed commercial
medians to documented market-area or barangay points. Only labels that land in
the functional metro enter training. A positive simplex regression tunes the
five component weights with leave-one-market-area-out validation, while
Philippine domain floors prevent implausible negative or near-zero effects for
highway access, establishments, and POIs. The generated
`data/models/landvalue_weight_model.json` is applied to all cities; without it,
the configured transparent weights remain the fallback.

## Export And Serve The Web App

Export the configured city:

```bash
python scripts/export_webapp.py
```

Export multiple cities:

```bash
python scripts/export_webapp.py --places "Cebu City, Philippines" "Iloilo City, Philippines"
```

Exports upsert these cities into the existing manifest, so previously saved
places remain available. Use `--replace-manifest` only when intentionally
rebuilding the complete saved-place list from the supplied `--places` values.
Real-city exports refuse to register a synthetic fallback when OSM lookup
fails.

Serve the app:

```bash
bash webapp/serve.sh
```

Then open:

```text
http://localhost:8010
```

The server serves static files and exposes:

```text
GET /api/build?place=<city name>
```

That endpoint streams Server-Sent Events while it builds a city, writes the
new `webapp/data/*` files, and upserts the city into `webapp/data/manifest.json`.
The browser uses that endpoint for the "Add a city" control.

The web app keeps the functional footprint and pricing independent in two
tabs: **Metro Area** never reads the price model, while **Commercial Prices** displays
the trained PHP/m² surface only for cells inside that footprint. Outside-metro
cells intentionally have null price fields because current listing evidence
does not support defensible rural estimates. A metro without a qualifying
local commercial anchor also remains null. It also includes a "Bodies of
water" layer toggle generated from cells excluded by the land mask plus mapped
OSM water polygons, so bays, rivers, and open-water gaps read as water instead
of empty holes.

For cities where text search is unreliable, the app also accepts an optional
exact OpenStreetMap object ID. Use `R...` for relations, `W...` for ways, or
`N...` for nodes. Bare numeric IDs are treated as relations, and OpenStreetMap
URLs are accepted too.

## Web Data Contract

The browser app is fed entirely by `webapp/data/`, written by
`scripts/export_webapp.py`. Property names are shortened to keep the payload
small; if you add or rename a field, change it in `export_webapp.py`
(`COMPONENTS` / `METRICS` / the `ex[...]` assignments) **and** in `webapp/app.js`.

`manifest.json`

- `cities[]`: one entry per city, each with `slug`, `name`, `place`, `osm_id`,
  `center` (`[lng, lat]`), `bbox` (`[minx, miny, maxx, maxy]`), the four layer
  filenames (`cells`, `metro`, `pois`, `water`), the counts `n_land`, `n_water`,
  `n_metro`, `n_connectors`, `n_pois`, the areas `metro_km2` / `city_km2` /
  `study_km2` / `land_km2`, `source` (`osm` or `synthetic`), and
  `source_error`, economic summary fields, price-model status/diagnostics, and
  local-anchor fields (`price_anchor_*`, baseline source, and interval method).
- Area accounting (feature version 2): `boundary_source` (`osm_geometry`,
  `point_buffer`, or `synthetic`), `admin_geometry_km2` (the OSM input polygon,
  which may include territorial water), `admin_land_km2` / `admin_land_source`
  / `admin_land_source_url` / `admin_land_note` (declared PSA 2013 land area
  from `reference_data/psa_city_land_area_2013.csv`, null when not on file),
  `metro_admin_ratio_pct` (metro polygon over PSA land area, null without a
  PSA row), `metro_unsmoothed_km2`, `metro_outside_admin_km2` (selected cells
  outside the administrative geometry), `admin_land_in_grid_km2` and
  `admin_land_excluded_km2` (administrative land inside the analysed land grid
  that the footprint excludes). `city_km2` is kept for compatibility and equals
  `admin_geometry_km2`.
- Two-tier fields: `core` (the `<slug>_core.geojson` polygon), `n_core`,
  `core_km2`, `core_population`; `provenance.core_thresholds` records the
  tier-1 bars. `travel_time` holds the reach summary: `source`, `cutoffs_min`,
  `extent_median_min`, `extent_p90_min`, `extent_unreachable_cells` and
  `reach[<minutes>]` with `cells`, `km2`, `population`, `core_cells`.
- Sensitivity fields: `stable_core_km2`, `sensitivity_envelope_km2`,
  `sensitivity_fringe_km2`, `stable_core_pct_of_base`, `possible_expansion_km2`,
  `base_sensitive_km2`, `sensitivity_road_step_km` (nine-run grid: POI bar
  ±1 row, road bar ±`metro.sensitivity_road_step_km`).
- `provenance`: `feature_version`, `feature_fingerprint` (hash of feature
  config + raw layer files), `road_length_basis` (`physical` from v2),
  `road_length_inflation` (directed ÷ physical length), `poi_identity`
  (`osm_element` or `geometry_fallback`), `poi_rows` / `poi_elements`, grid
  settings and the delineation thresholds used.
- City raster fields: `population_source`, `metro_population` (WorldPop counts
  summed within the metro, separate from area-level economic `population`),
  `n_urban_centre` (whole study area), `n_metro_edge` (metro cells on the outer
  study-grid edge, shown as a possible-clipping notice), `ntl_source` (`calibrated:<file>`,
  `gibs_black_marble_relative`, `unavailable`, `disabled`, or `synthetic_skipped`),
  and nullable `ntl_error`.
- `components`: the five model component keys, in slider order.
- `component_labels`: human labels for those five.
- `weights_default`: default component weights (also the reset target).
- `metrics`: exported metric definitions used by the two view tabs.
- `poi_categories`: category names (match POI `cat`).

`<slug>_cells.geojson` — one feature per land cell:

| key | meaning |
| --- | --- |
| `id` | H3 index (feature id via `promoteId`) |
| `lv` | precomputed land-value index (default weights) |
| `rvs` | cell share of scored study-area value (`score × area / total`) |
| `ppsm` | trained estimated commercial land price, PHP/m²; null outside the functional metro or without matched deposit evidence |
| `plo` / `phi` | price interval with the same metro-only scope: local anchor-confidence bounds where qualified, otherwise held-out-city residual bounds |
| `c0..c4` | normalized components, order = `manifest.components` |
| `ea` | establishment access (gravity) |
| `pwd` | POI weighted density |
| `rdk` | road density, km per cell |
| `dcbd` | distance to downtown, km |
| `pc` | POI count in cell |
| `bs` | built-up score |
| `mt` | in metro (0/1) |
| `sc` / `se` | stable core / sensitivity envelope membership under the nine-run POI/road threshold grid (0/1); omitted with `--no-sensitivity` |
| `mc` | in the tier-1 core (0/1); always a subset of `mt` |
| `tt` | inbound road travel time to the CBD in minutes (free-flow class speeds); null when unreachable by road within the walking fallback |
| `cn` | connector cell used to bridge a supported land gap (0/1) |
| `ou` / `nu` | OSM urban eligibility / calibrated-lights-plus-roads eligibility (0/1) |
| `pop` / `pd` | raster population count / population per km²; omitted when disabled or synthetic |
| `uc` | membership in an H3 population urban centre (0/1) |
| `ntl` | mean night-light intensity; interpretation comes from `ntl_source` |

The land-value index is recomputed **in the browser** from `c0..c4` and the
weight sliders (`Σ wᵢ·cᵢ / Σ wᵢ`, then min-max to 0-100), so tuning is instant
and server-free. `<slug>_water.geojson` features carry `id` + `kind`
(`excluded_cell` or `mapped_water`); `<slug>_pois.geojson` features carry `cat`.

## Configuration

Most project behavior is controlled from `config.yaml`.

Important fields:

- `city.place`: OSM-geocodable city name.
- `city.osm_id`: optional exact OSM boundary object tried before fuzzy place
  search.
- `city.osm_id_fallbacks`: hardcoded fallback IDs for known troublesome city
  names in the web app builder. Current examples include Bacolod City
  (`R11349321`), Puerto Princesa City (`R9481097`), and Zamboanga City
  (`R3617877`).
- `city.place_aliases`: simple name aliases for ambiguous searches. `surigao`
  currently maps to `Surigao City, Philippines`.
- `city.study_buffer_km`: buffer around the official city boundary.
- `grid.h3_resolution`: H3 resolution. Resolution 8 is the current city-scale
  default.
- `cbd.lat` / `cbd.lng`: optional manual CBD override. Leave both `null` for
  auto-detection.
- `poi_categories`: OSM tags and weights used for establishment pull.
- `roads.major_classes`: OSM highway classes treated as arterials.
- `water.require_reachable`: when true, removes likely sea cells that have no
  nearby roads, POIs, or boundary contact.
- `landvalue.decay_scale_km`: distance decay scales for accessibility.
- `landvalue.weights`: model component weights.
- `weight_model.labels_file` / `weight_model.artifact`: source-backed spatial
  market labels and the learned positive-weight artifact.
- `weight_model.prior_weights` / `minimum_weights`: Philippine domain prior and
  monotonic floors used to stabilize the small spatial sample.
- `weight_model.regularization_grid`: candidates selected by the spatial
  training loop's leave-one-market-area-out validation.
- `economics.reference_file`: generated bank/population/fiscal feature table.
- `price_model.market_observations_file` / `price_model.artifact`: tracked
  cross-city market observations and trained artifact. `labels_file` is
  reserved for future coordinate-rich listing imports.
- `price_model.top_market_anchors_file`: deduplicated prime-area listings used
  only for qualifying local price anchors; these rows do not retrain or
  overweight the cross-city estimator.
- `price_model.minimum_market_observations` / `minimum_market_cities`: training
  safety guard.
- `price_model.minimum_top_anchor_observations`, `top_anchor_score_quantile`,
  and `relative_score_elasticity`: local-anchor quality gate and index-spread
  controls.
- `price_model.comparable_city_fallback`: donor count, deposit/cell similarity
  bandwidth, exact deposit-ratio exponent, and uncertainty limits used for
  metros without local commercial listings.
- `price_model.relative_score_blend`: how strongly the learned price surface is
  pulled toward the score-and-area relative allocation while preserving its
  citywide average.
- `metro.min_poi_per_cell` / `metro.min_road_km_per_cell`: the **absolute** bar
  for a cell to count as urban (establishments OR road density, per H3 cell).
- `metro.min_establishment_access_for_road_cell`: road-only cells need at least
  this much nearby establishment gravity before they count as urban.
- `metro.bridge_gap`: how many H3 rings the contiguous metro may jump to cross
  excluded non-land cells, such as water channels. It does not jump ordinary
  non-urban land.
- `metro.connector_gap`: maximum number of weak-but-supported land cells that
  can be added to attach the CBD-connected metro to a meaningful nearby urban
  component.
- `metro.connector_min_component_cells`: minimum size of an outside urban
  component before connector cells may attach it.
- `metro.connector_min_road_km_per_cell` /
  `metro.connector_min_establishment_access`: evidence required for each
  connector cell.
- `osm.overpass_urls`: Overpass endpoints tried in order when downloading OSM
  roads, POIs, and water.
- `osm.point_boundary_km`: radius used when OSM has a city point but no boundary
  polygon.

## Measurement conventions (feature version 2)

Feature tables carry a `feature_version` and a `feature_fingerprint`. A cached
table whose fingerprint differs from the current feature configuration and raw
layer files is rebuilt from the cached OSM layers instead of being reused, so
published numbers cannot silently come from an older measurement.

- **Road length is physical.** OSMnx exports one directed edge per direction,
  so a two-way street appeared twice and directed length was ~1.9-2.0× the
  unique geometry in the study cities. `features.physical_roads` collapses
  edges with identical normalized geometry; geometrically distinct parallel
  carriageways stay separate. `road_density_km` is now physical km per cell
  and `road_density_km_directed` is retained for the transition audit. The
  raw road layer keeps `u`, `v`, `key`, `osmid` and `oneway`, and keeps
  disconnected components (islands) because connectivity is decided on the H3
  lattice, not the graph.
- **Establishments are distinct OSM elements.** One element that matches
  several categories (a mall with a bank) counts once; its primary category is
  the highest-weight match and all matches are kept in `categories`. Legacy
  layers without element identity fall back to exact-point deduplication
  (`poi_identity = geometry_fallback`).
- **Raster windows are integer-aligned.** Population and calibrated-light
  reads snap the requested window outward to whole pixels, so a cell's count
  does not depend on the requested bounding box. Population aggregates are
  cache version 2.
- **Administrative denominators are declared land areas.** Ratios use the PSA
  2013 land area where the city is on file; the OSM polygon area is still
  reported as `admin_geometry_km2`. Selected area outside the boundary and
  administrative land excluded from the footprint are reported separately.
- **Two tiers.** Tier 2 (extent, `in_metro`) is the CBD-connected settled
  footprint; tier 1 (core, `in_metro_core`) applies the same rule shape with
  stricter bars inside the extent, an urban-centre density floor (1,500/km²)
  on road-only cells and no land connectors. Road-only cells in the extent
  need the DEGURBA cluster floor (300/km²). Both floors are declared
  constants (`metro.min_pop_density_for_road_cell`,
  `metro_core.min_pop_density_for_road_cell`) and are skipped when population
  is disabled.
- **Road travel time is the functional layer.** `src/metro/traveltime.py`
  routes inbound time to the CBD on the directed OSM drive graph at free-flow
  class speeds (`travel_time.speeds_kph`), caches it per grid, and reports
  reach summaries at 30/45/60 minutes. `metro.max_travel_time_min` (default
  null) can turn it into a hard cut. Philippine commuting is road-based, so
  this is the honest commute proxy; it ignores congestion, waiting and ferries.
- **Thresholds are calibrated on declared cities and frozen.**
  `reference_data/paper_cohort.json` names the 17-city cohort and the five
  calibration cities. `scripts/validate_ghsl.py --calibrate` scores a POI/road
  grid on the calibration cities only against GHS-SMOD; the chosen bars are
  written to `config.yaml` and then the held-out cities are scored once.

External validation (read-only; downloads GHSL 100 m built-up tiles and the
1 km SMOD grid into `data/ghsl_cache/` on first use):

```bash
python scripts/validate_ghsl.py --calibrate --tier extent --output-json output/rerun_v2/calibration.json
python scripts/validate_ghsl.py --calibrate --tier core --output-json output/rerun_v2/calibration_core.json
python scripts/validate_ghsl.py --output-json output/rerun_v2/validation.json --output-md output/rerun_v2/validation.md
python scripts/rebuild_cohort.py --output-json output/rerun_v2/rebuild_log.json
```

## Metro Principles

- The administrative boundary is only the study envelope.
- Downtown is detected from the smoothed built-up core, with road density
  carrying the signal when POI data is sparse.
- A cell is **urban** by an absolute bar — enough establishments *or* a
  dense-enough road grid with nearby establishment gravity, or membership in
  a population urban centre — **not** a
  percentile of the city's own distribution. This keeps the metro from being
  capped at a fixed fraction of a city, while keeping rural road corridors in
  very large city limits out of the metro.
- The metro area is the urban cells **contiguously connected to downtown** on
  the H3 graph, allowing small **bridged gaps** only across excluded non-land
  cells so a district separated by a channel is not dropped, while mountain or
  rural land gaps do not attach a separate city.
- A short chain of **connector cells** may bridge ordinary land only when every
  connector has local road/access evidence and it joins the core to a sizable
  nearby urban component. Connector cells are flagged separately in the web app
  so they can be highlighted and audited.
- Relative land-value / density ranks are for **price prediction only**; the
  metro boundary never uses them.
- Population centres can qualify cells with missing OSM activity. All cells
  must survive the land mask, and disconnected centres stay outside the metro.
- An OR rule adds evidence; it does not veto OSM-only towns. The app flags study
  areas with no ≥50k population centre (e.g. Talibon) for metropolitan-status review.

## Model Summary

The first layer is intentionally unsupervised and interpretable:

```text
value = sum(weight_i * normalize(component_i)) / sum(weight_i)
```

Components:

```text
access_cbd
access_major_road
establishment_access
poi_density
road_density
```

Distance features become access scores with exponential decay. Density and
gravity-style features are percentile ranked to reduce the impact of skew and
outliers. The final `land_value_index` is min-max scaled to 0-100. Its unit-safe
relative allocation is:

```text
cell_value_share_i = score_i * cell_area_i / sum(score_j * cell_area_j)
cell_price_multiplier_i = score_i / area_weighted_mean(score)
```

The second layer fits an extra-trees regressor to a commercial market-level
`log(PHP/m²)` baseline using population, metro/city deposits, deposit counts,
deposits per capita, and available BLGF tax receipts. It excludes the city name
itself and validates by holding out whole cities. When the target city has a
source-linked local market observation, that observed level calibrates the ML
baseline. Without local observations, the model selects the three anchored
cities with the closest bank deposits per analyzed land cell and calculates:

```text
donor_implied_price = donor_anchor_price
                    * (target_deposits / target_land_cells)
                    / (donor_deposits / donor_land_cells)
city_baseline = similarity_weighted_mean(donor_implied_price)
cell_price = city_baseline * cell_score / area_weighted_mean(metro_scores)
```

Thus the area-weighted mean of the metro-cell estimates equals the inferred
city baseline exactly; outside-metro cells remain null.

The target remains an advertised commercial vacant-land price unless true
transaction labels are supplied. It is an automated valuation estimate, not
an appraisal or a guaranteed sale price. The current 38-observation artifact
reports a held-out-city MAE of about PHP 42,475/m² and median absolute
percentage error of 59.6%. Local anchors therefore take precedence. Comparable-
city estimates disclose their donor cities and deposit/cell ratios in the web
app and should be treated as lower-confidence indicative estimates.

The metro footprint is a graph problem over the H3 lattice, kept independent of
the relative land-value score:

1. Mark a cell urban by an absolute bar: `poi_count >= metro.min_poi_per_cell`
   OR road density/access, where `road_density_km >= metro.min_road_km_per_cell`
   and `establishment_access >= metro.min_establishment_access_for_road_cell`.
2. Find the H3 cell containing the CBD, or the nearest urban cell to it.
3. Grow the contiguous urban component from that seed, allowing steps of up to
   `metro.bridge_gap` rings only when the skipped cells are outside the land
   grid, such as water/excluded cells.
4. Optionally add connector cells across short supported land gaps when they
   attach a sizable nearby urban component, then regrow the final component over
   urban plus connector cells.

(`builtup_score` is still computed as a relative rank, but only as a web-app
display metric — it no longer decides the boundary.)

## Data And Generated Files

Generated files are intentionally not committed:

- `data/osm_cache/*.parquet`
- `data/*_features_*.parquet`
- `data/*_metro_*.geojson`
- `data/*_context_map_*.html`
- `data/economic_features.csv`
- `data/commercial_land_price_listings.csv`
- `data/models/land_price_model.{joblib,json}`
- `data/models/landvalue_weight_model.json`
- `webapp/data/*.geojson`
- `webapp/data/manifest.json`

Keep `data/.gitkeep` and `webapp/data/.gitkeep`.

## Development Notes

- The code imports local modules by inserting `src/` into `sys.path` from the
  scripts. There is no package install step yet.
- `src/metro/grid.py` wraps the H3 API so both H3 v3 and v4-style names can be
  tolerated.
- `src/metro/data.py` uses exact OSM ID lookup with `by_osmid=True` when
  `city.osm_id` is provided, then falls back to text search if the exact lookup
  fails. Text geocoding rejects non-administrative polygons such as schools,
  airports, malls, or parks before they can poison the city boundary cache.
- POIs are fetched with one combined Overpass query and then classified into
  local categories. If that combined request fails, the loader falls back to the
  older category-by-category fetch.
- `pipeline.run()` always reruns the cheap land-value and metro model after
  loading cached features, then attaches current economic context and applies a
  compatible price artifact when present. A compatible learned spatial-weight
  artifact replaces the fallback component weights before the score is built.
  Cached parquet stores feature-stage outputs only.
- Cached feature tables are checked against the loaded city geometry before
  reuse, so old synthetic fallback outputs cannot silently place a real city in
  the wrong geography.
- OSM ID-backed caches include the ID in their cache key so exact lookups do not
  reuse fuzzy-search caches for the same city name.
- Some OSM places only geocode to a point, not a polygon. For those, the backend
  creates a small point-buffer boundary so the app can still build a city-scale
  study area instead of falling back to a province.
- `export_webapp.py` writes `<slug>_water.geojson` for the water toggle. It is
  visual context only; water cells are still excluded from the land-value model.
- `export_webapp.py` shortens property names for browser payload size. If you
  add or rename model fields, update both `COMPONENTS`/`METRICS` there and the
  matching logic in `webapp/app.js`. See "Web Data Contract" above.
- `webapp/index.html` loads `style.css?v=N` and `app.js?v=N` with a version
  query. After editing either asset, bump `N` in both `<link>`/`<script>` tags,
  or browsers may serve a stale cached copy on reload.
- Dataset CLI builds may silently fall back to synthetic data when OSM fails.
  Web exports and the browser city builder reject accidental synthetic fallback
  for real city requests before changing browser files or the manifest.

## Roadmap

Ordered by value-per-effort for the current goal (an accurate built-up metro
footprint), not by ambition.

### Tier 1 — biggest wins next

**1. Electrification & grid infrastructure** *(topical: Visayas supply is
constrained, and power is now a first-order siting constraint)*

- *Night-time lights* — **integrated as supporting evidence** (`src/metro/nightlights.py`,
  `scripts/prototype_nightlights.py`). Zonal **mean** per H3 cell (radiance is
  an intensity, unlike population counts which are summed). Source-agnostic:
  it uses a calibrated VIIRS GeoTIFF if you supply one (EOG VNL / NASA
  VNP46A — both behind a free login, so they can't be fetched unattended), and
  otherwise falls back to the open **NASA GIBS Black Marble WMS**, an 8-bit
  RGB visualisation that is a *relative* index only. Multi-year calibrated
  composites would also measure metro *growth*.
- *Grid assets from OSM* — already reachable with the existing OSMnx layer:
  `power=plant` (+`plant:source`: geothermal in Leyte/Negros, coal, solar,
  wind, hydro, diesel), `power=substation` (+`voltage`), `power=line` /
  `minor_line` / `tower`. Derive `dist_to_substation_km`,
  `dist_to_transmission_km`, and nearby capacity by voltage class. Transmission
  (NGCP) is reasonably mapped in PH; distribution is patchy.
- *Tariffs & reliability by franchise area* — ERC-published distribution
  utility rates and SAIDI/SAIFI reliability indices, joined by DU/electric-
  cooperative franchise area (VECO–Cebu, MORE–Iloilo, CENECO/NONECO–Negros,
  LEYECO–Leyte, ZAMCELCO–Zamboanga). Semi-structured; moderate scraping effort.
  A real cost-of-operation input for industrial/commercial siting.
- *Deprioritised:* live outage feeds — mostly unstructured social-media posts,
  high effort and low reliability.

**2. Gridded population — integrated into delineation** (`src/metro/population.py`,
`scripts/prototype_population.py`). WorldPop 100 m constrained counts for PHL
(~9.5 MB, downloaded once) summed per H3 cell, plus the EU/UN/GHSL **Degree of
Urbanisation** classifier (urban centre ≥1,500/km² & ≥50k; urban cluster
≥300/km² & ≥5k). Gives metro *population* and a citable standard alongside the
OSM rule. This is an H3 adaptation, not the official 1 km² DEGURBA product.
See "Prototype findings" below.

**3. Built-up surface** — GHSL `GHS-BUILT-S` (100 m built-up fraction). Pairs
with population for the Degree-of-Urbanisation method; another absolute signal.

### Tier 2 — accuracy and realism

- **Terrain buildability** — Copernicus GLO-30 / SRTM DEM → slope per cell.
  Gives a principled "unbuildable" mask (it is why western Cebu's mountains are
  correctly excluded today only as a side effect of having no POIs/roads).
- **Network travel time** — route on the OSMnx graph instead of straight-line
  distance; build 15/30/45-minute isochrones from the CBD. A commuting-flow
  definition is arguably the *truest* metro boundary (US MSAs are built that
  way) and directly serves the traffic/commute goal.
- **Transit, ports, airports** — seaports, airports, and mapped PUV/bus routes
  as gateway and corridor features.
- **Hazard layers** — UP/Project NOAH flood and storm-surge, landslide
  susceptibility. Affects buildability and, later, value.

### Tier 3 — engineering & rigour

- Package with `pyproject.toml` so scripts can drop manual `sys.path` inserts.
- Extend tests to H3 grid construction and the full water/land mask. Tests now
  cover raster aggregation/caching, urban eligibility, gap connectivity, OSM
  failure recovery, economics, manifest, pricing, and weight training.
- Validate delineated footprints against an external reference (PSA urban
  barangay classification, or GHSL urban centres) and report agreement.

### Deferred — land valuation (future project)

- Completed-sale / registry labels so asking-price bias can be measured and
  corrected; the current listings are thin and unevenly distributed.
- A source-specific, authorized collector for recurring commercial-lot exports,
  with drift monitoring by observation date.
- Until then, treat peso outputs as indicative and prefer the relative index.

## Rerun v2 results (2026-09-13, two-tier product)

The numbers below are generated from run artifacts (`output/rerun_v2/`):
`paper_tables.md` (Tables 1-3), `validation.json`, `calibration*.json`,
`rebuild_log.json` (layer SHA-256 per city). Do not hand-edit them; rerun
`scripts/build_paper_tables.py` and `scripts/build_abstract_md.py`.

Headline changes versus the 6 September numbers, and why:

- Road length is physical (directed/physical 1.92-1.99× in the cohort) and
  establishments are distinct OSM elements, so the old 4 km directed bar was
  replaced. Road-only cells now also need the DEGURBA cluster density
  (300/km²), which stops highway ribbons and farmland road grids qualifying on
  geometry alone. With the floor active the extent bar was calibrated on the
  five calibration cities against CBD-connected GHS-SMOD (plateau 0.5-1.0 km,
  POI bar irrelevant) and frozen at 0.75 km.
- Two tiers: the extent (`in_metro`) and a dense core (`in_metro_core`, same
  rule with a 1,500/km² floor, no land connectors). Core bars are immaterial
  (IoU 0.66-0.68 across the whole grid) and were frozen at POI 3 / 1.0 km.
- Denominators are PSA 2013 declared land areas; Surigao is flagged as a proxy
  circle.
- Held-out (12 cities): extent IoU 0.41 against the SMOD urban-cluster extent
  with precision 0.89 and recall 0.43 (conservative by design); core IoU 0.56
  against SMOD semi-dense-and-denser classes (precision 0.71, recall 0.70).
  Mean built-up fraction is 0.030-0.149 inside the extent versus 0.001-0.012
  outside. Stable cores are 79-100% of base area.
- Road travel time to the CBD is exported per cell and summarised at 30/45/60
  minutes; 98-100% of each extent lies within 60 free-flow minutes.
- Disclosure: the held-out cities were scored once under the pre-floor rule
  and once after; the floor was introduced on domain grounds, not on those
  scores. See `ALGORITHM_REVIEW.md`.

The sections that follow are retained as history of the pre-v2 prototypes;
their absolute numbers are superseded.

## Prototype findings — population & night lights (historical, pre-v2)

The layers are now integrated; these commands remain read-only diagnostics.
The population report shows summed H3 area, both combined and OSM-only IoU,
administrative area, and metro/admin ratio (using the same smoothed polygon as
the export). `--output-json /tmp/metro-comparison.json` saves
an optional generated comparison report. Any failed city makes the check fail.

Run them (they do not touch exports):

```bash
python scripts/prototype_population.py                  # all manifest cities
python scripts/prototype_population.py --detail "Zamboanga City"
python scripts/prototype_nightlights.py --places "Cebu City" "Butuan City"
```

**Historical prototype baseline (before integration and cache repairs).**

**1. DEGURBA independently validates the metro.** For Cebu the urban-centre
population comes out at **2.86 M** against a ~2.85 M 2020-census Metro Cebu —
from a completely different signal than the POI rule, which agrees at IoU 0.68.

| City | POI metro km² | metro pop | DEGURBA centre km² | centre pop | IoU |
| --- | ---: | ---: | ---: | ---: | ---: |
| Cebu City | 339.5 | 2,763,370 | 287.5 | 2,857,350 | 0.68 |
| Davao City | 474.5 | 1,651,532 | 210.9 | 1,526,238 | 0.38 |
| Cagayan de Oro | 216.7 | 879,529 | 124.7 | 854,189 | 0.47 |
| Iloilo City | 199.9 | 648,456 | 121.5 | 593,453 | 0.51 |
| Zamboanga City | 139.8 | 627,989 | 95.6 | 619,915 | 0.49 |
| **Butuan City** | **0.0** | **0** | **31.2** | **141,203** | **0.00** |
| Talibon (Bohol) | 55.6 | 47,272 | **0.0** | **0** | 0.00 |

**2. Population exposes the POI rule's mapping bias.** Butuan returns 0 POIs, so
the POI rule sees *no city at all* — while population finds a 31 km² urban
centre of 141k people. Conversely Talibon gets 55.6 km² from POIs but has no
≥50k high-density cluster, so DEGURBA correctly calls it a town, not a metro.
The two signals disagree in opposite directions. The integrated OR rule
recovers missed cells but does not remove OSM-only towns; those remain flagged
for review rather than being silently labelled population-defined metros.

**3. It caught a geocoding bug.** "San Carlos City, Negros Occidental,
Philippines" was resolving to **San Carlos, Cojedes, Venezuela** (lng −68.6).
The population raster had no data there, which surfaced it. Fixed with an
`osm_id` fallback (`R145727`) plus a new `city.country_bbox` guard that rejects
any geocode landing outside the Philippines. POIs went 46 → 526.

**4. Night lights track population.** Spearman ρ(NTL, log pop density) = **0.73**
for Cebu, with metro cells 4.3× brighter than non-metro (176 vs 41); Zamboanga
separates 9× (109 vs 12). Lower ρ in smaller cities (0.38-0.44) is expected
from the 8-bit GIBS fallback — a calibrated VNL raster should improve it.
*Caveat:* the "bright cells outside metro" counter uses a 90th-percentile cut,
so it always flags ~10% of cells and should not be read as pure error.

## Integration findings (2026-09-06) — historical, pre-v2 numbers

- Butuan's boundary was correct: [OSM R14141553](https://www.openstreetmap.org/relation/14141553).
  The empty cached POI layer was reproducible when the combined request and
  every category retry failed: the first failure was included in an eight-item
  counter, producing nine failures and bypassing the error check. Errors now
  propagate to the next endpoint. A successful combined response yields **906
  classified POIs**. `--rebuild` now reloads OSM layers as well as features and
  raster aggregates; successful raw OSMnx HTTP caches remain reusable.
- Ormoc had selected the **0.834 km² City Proper district**, not a point buffer;
  Tagbilaran had selected **0.037 km² Island City Mall**. The pinned city
  relations are [Ormoc R5426241](https://www.openstreetmap.org/relation/5426241)
  and [Tagbilaran R16062887](https://www.openstreetmap.org/relation/16062887).
  Pins apply to CLI and web builds. Cached geocodes are revalidated too.
- Connection errors and timeouts now try the next Overpass endpoint directly;
  category-by-category fallback remains for query/processing failures. This
  avoids eight repeated network timeouts when a service is unavailable.
- Population and night lights run after OSM feature loading and before the
  model. Aggregates in ignored `data/raster_cache/` are keyed by H3 cells,
  settings and raster file identity/mtime. Population is **summed**, lights
  are **averaged**. Raster files must be north-up EPSG:4326.
- `population.enabled` and `nightlights.enabled` are now effective. Synthetic
  builds skip both without network access. An enabled population-layer failure
  stops a real build, so it cannot silently publish a different boundary.
  Optional night-light failures are exposed as `ntl_source: unavailable` and
  retried next run. If calibrated lights are configured as a boundary input,
  their failure also stops the build.
- `metro.min_calibrated_ntl_for_road_cell` defaults to null. Set it only after
  validating a supplied VIIRS product; it corroborates the existing absolute
  road bar. **GIBS never decides urban eligibility**, even with this setting.
- Cebu retains **2,857,350** population-centre residents, **0.68 OSM-only IoU**,
  and **0.73** night-light/population Spearman correlation. Combined IoU is
  **0.75**. The ratio comparison and full 17-city table are in `ABSTRACT.md`.

## Known data gaps

- **Talibon** still has an OSM activity footprint with no ≥50k high-density
  population centre. An OR rule cannot resolve this false-positive concern;
  the app explicitly flags it. External urban-area validation remains needed.
- **Surigao City (469 POIs after boundary-cache revalidation)** has sparse OSM
  mapping; the population signal
  provides an independent check, but the footprint still depends on the study
  envelope and land mask.
- WorldPop is a modelled 2020 population surface, and the open GIBS fallback is
  a 2016 relative visualisation. Neither establishes current commuting flows.
- Population centres are identified within the OSM-derived land grid and study
  buffer; missing land cells and clipped clusters can still suppress evidence.
- Butuan, Ormoc, Tagbilaran and San Carlos geocoding/fetch issues described above
  are repaired. Other ambiguous place names still need boundary review.

The browser uses MapLibre with OpenStreetMap standard raster tiles (no API
key or API-key watermark), desaturated beneath the H3 overlay. The visible
OpenStreetMap contributor credit is required attribution. Browser caching and
normal on-screen tile loading follow the [OSMF tile policy](https://operations.osmfoundation.org/policies/tiles/);
there is no tile prefetch or offline download feature. The generated local
manifest bypasses cache and GeoJSON revalidates on load so newly built cities
appear immediately; those settings do not apply to remote basemap tiles. The shared public tile
service is suitable for modest interactive use; use a dedicated provider or
self-hosted tiles if traffic grows.


## Additional study cities (2026-09-08) — historical, pre-v2 numbers

Verified relation pins and spelling/place aliases cover these nine additions.
“Naga” means Naga City, Camarines Sur; “Illigan City” resolves to Iligan City.
Pins for Naga, Valencia and San Fernando are province-specific so they do not
capture namesakes in other provinces. Metro Manila uses the NCR region, not
Manila City alone; its OSM boundary includes offshore water.

```bash
python scripts/export_webapp.py --places \
  "Metro Manila" "Legazpi" "Naga" "Dipolog City" "Illigan City" \
  "Valencia City, Bukidnon" "Kabankalan City, Negros" \
  "San Fernando, Pampanga" "Baguio City"
```

| Core place | Admin area (km²) | Metro area (km²) | Metro / admin | Metro population | Edge cells |
| --- | ---: | ---: | ---: | ---: | ---: |
| Metro Manila | 907.0 | 1,537.4 | 169.5% | 20,618,191 | 54 |
| Legazpi City | 236.5 | 87.5 | 37.0% | 253,254 | 0 |
| Naga City | 79.6 | 119.1 | 149.6% | 396,959 | 0 |
| Dipolog City | 419.2 | 66.3 | 15.8% | 159,668 | 0 |
| Iligan City | 954.7 | 95.4 | 10.0% | 349,728 | 0 |
| Valencia City, Bukidnon | 641.1 | 86.8 | 13.5% | 135,365 | 0 |
| Kabankalan City | 686.1 | 25.2 | 3.7% | 41,418 | 0 |
| San Fernando City, Pampanga | 75.7 | 622.3 | 822.1% | 1,719,777 | 17 |
| Baguio City | 57.6 | 132.1 | 229.3% | 580,861 | 0 |

The edge counts make the two largest-envelope results explicitly provisional.
Kabankalan has no qualifying ≥50,000-person population centre, so its small
footprint is an OSM-supported activity centre rather than population evidence
of metropolitan status. Automatic CBD candidates stay inside the requested
core boundary; this prevented San Fernando from seeding on a neighbouring
centre, although its connected footprint still reaches the study edge.

Audit saved metros without changing exports:

```bash
python scripts/audit_metros.py --output-json /tmp/metro-audit.json
```

The audit reports metro cells at the outer study-grid edge, whether the detected
CBD lies in the input boundary, population/OSM-only support, directed-road
length inflation relative to unique geometry, and a nine-run sensitivity grid
that moves the POI and road bars separately and jointly by one. It reports the
intersection as the stable core and union-minus-intersection as the sensitivity
fringe. These are robustness diagnostics, not accuracy scores or confidence
intervals. Read
[`ALGORITHM_REVIEW.md`](ALGORITHM_REVIEW.md) for the interpretation and priorities.

## Second city extension (2026-09-08) — historical, pre-v2 numbers

```bash
python scripts/export_webapp.py --places \
  "General Santos City" "Dagupan" "Laoag Ilocos" \
  "Lucena City" "Pagadian City" "Tandag City (Surigao del Sur)" \
  "Kidapawan City" "Koronadal City" "Tacurong City"
```

| Core place | Admin/proxy area (km²) | Metro area (km²) | Metro / admin | Metro population | Edge cells |
| --- | ---: | ---: | ---: | ---: | ---: |
| General Santos City | 672.1 | 302.5 | 45.0% | 629,514 | 0 |
| Dagupan | 161.0 | 290.9 | 180.7% | 771,728 | 7 |
| Laoag, Ilocos Norte | 200.7 | 302.6 | 150.8% | 289,520 | 0 |
| Lucena | 225.8 | 137.3 | 60.8% | 428,760 | 0 |
| Pagadian | 200.7 | 56.1 | 28.0% | 226,444 | 0 |
| Tandag | 200.7 | 19.0 | 9.5% | 38,412 | 0 |
| Kidapawan | 295.0 | 123.1 | 41.7% | 146,106 | 0 |
| Koronadal | 277.4 | 214.5 | 77.3% | 247,238 | 0 |
| Tacurong | 137.0 | 69.4 | 50.7% | 78,729 | 0 |

Laoag, Pagadian and Tandag currently resolve to explicit OSM city nodes rather
than administrative polygons, so their 200.7 km² denominators are the configured
8 km point-buffer proxies. Tandag has no qualifying ≥50,000-person population
centre and is flagged as an OSM-only footprint. Dagupan has seven
selected cells at the study-grid edge and is flagged as possibly clipped.

Cauayan was removed from the published catalog on 2026-09-08. Its footprint had
no qualifying population urban centre and changed sharply under the threshold
stress test, so it was not reliable enough for the current app.

## Northern Luzon city adjustment (2026-09-08) — historical, pre-v2 numbers

```bash
python scripts/export_webapp.py --places \
  "Tuguegarao" "Cabanatuan, Nueva Ecija" --rebuild
```

| Core place | Admin area (km²) | Metro area (km²) | Metro / admin | Metro population | Edge cells |
| --- | ---: | ---: | ---: | ---: | ---: |
| Tuguegarao | 121.7 | 67.0 | 55.1% | 189,883 | 0 |
| Cabanatuan | 188.6 | 332.5 | 176.3% | 613,935 | 0 |

Both use exact OSM administrative relations and contain qualifying WorldPop
urban-centre cells. Santiago, Isabela was not added because OSM currently
resolves it only to a city-centre point; using it would require an 8 km proxy
boundary rather than a verified administrative polygon.

## Static deployment

The hosted app is a read-only explorer; city generation remains available from
the local Python server. Stage only the current manifest and its referenced
generated files, then deploy that directory:

```bash
python scripts/stage_vercel.py
vercel --prod --yes --cwd /tmp/metro-mapping-vercel
```

This keeps generated GeoJSON out of Git while including it in the deployment.
The app links to a concise methodology page at `/methodology`.
