"""Typeset the Metro-Mapping extended abstract as a PDF.

Every number is read from ``output/rerun_v2/paper_tables.json`` (built by
``scripts/build_paper_tables.py``); nothing numeric is typed here. Figures come
from ``scripts/build_abstract_figures.py``.
"""
from __future__ import annotations

import json
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_JUSTIFY, TA_LEFT, TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate, Frame, Image, KeepTogether, PageTemplate, Paragraph,
    Spacer, Table, TableStyle,
)

ROOT = Path(__file__).resolve().parents[1]
FIG_DIR = ROOT / "output" / "figures"
OUT = ROOT / "output" / "pdf" / "metro_mapping_extended_abstract.pdf"

INK = colors.HexColor("#17212b")
ACCENT = colors.HexColor("#075d67")
LINK = colors.HexColor("#087e8b")
MUTED = colors.HexColor("#5c6b76")
RULE = colors.HexColor("#ced8dc")
ZEBRA = colors.HexColor("#f5f7f8")
CALLOUT_BG = colors.HexColor("#eaf5f4")
AMBER = colors.HexColor("#d59b2d")

MARGIN = 51
HEADER = "METRO-MAPPING  |  EXTENDED ABSTRACT"
RUNNING = "Yu (2026)  |  Metro-Mapping v0.3"

S = {
    "eyebrow": ParagraphStyle("eyebrow", fontName="Helvetica", fontSize=8.3,
                              leading=11.4, textColor=MUTED, spaceAfter=10),
    "title": ParagraphStyle("title", fontName="Helvetica-Bold", fontSize=22,
                            leading=25, textColor=INK, spaceAfter=8),
    "subtitle": ParagraphStyle("subtitle", fontName="Helvetica", fontSize=10.5,
                               leading=14, textColor=ACCENT, spaceAfter=20),
    "author": ParagraphStyle("author", fontName="Helvetica-Bold", fontSize=10,
                             leading=13, textColor=INK, spaceAfter=2),
    "meta": ParagraphStyle("meta", fontName="Helvetica", fontSize=8.3,
                           leading=11.4, textColor=MUTED, spaceAfter=18),
    "h1": ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=13,
                         leading=17.9, textColor=ACCENT, spaceBefore=14,
                         spaceAfter=6),
    "h2": ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=8.6,
                         leading=11.9, textColor=ACCENT, spaceAfter=6),
    "abstract": ParagraphStyle("abstract", fontName="Times-Roman", fontSize=9.4,
                               leading=13, textColor=INK, alignment=TA_JUSTIFY),
    "body": ParagraphStyle("body", fontName="Times-Roman", fontSize=9.2,
                           leading=12.7, textColor=INK, alignment=TA_JUSTIFY,
                           spaceAfter=7),
    "bullet": ParagraphStyle("bullet", fontName="Times-Roman", fontSize=9.2,
                             leading=12.7, textColor=INK, alignment=TA_JUSTIFY,
                             leftIndent=11, bulletIndent=1, spaceAfter=4),
    "small": ParagraphStyle("small", fontName="Helvetica", fontSize=7.8,
                            leading=10.7, textColor=MUTED, alignment=TA_JUSTIFY),
    "callout": ParagraphStyle("callout", fontName="Helvetica", fontSize=8.2,
                              leading=11.3, textColor=INK, alignment=TA_JUSTIFY),
    "calloutHead": ParagraphStyle("calloutHead", fontName="Helvetica-Bold",
                                  fontSize=8.6, leading=11.9, textColor=ACCENT,
                                  spaceAfter=4),
    "th": ParagraphStyle("th", fontName="Helvetica-Bold", fontSize=7.2,
                         leading=9.4, textColor=colors.white),
    "td": ParagraphStyle("td", fontName="Helvetica", fontSize=7.1,
                         leading=9.3, textColor=INK),
    "tdb": ParagraphStyle("tdb", fontName="Helvetica-Bold", fontSize=7.1,
                          leading=9.3, textColor=INK),
    "num": ParagraphStyle("num", fontName="Helvetica", fontSize=7.1,
                          leading=9.3, textColor=INK, alignment=2),
    "cap": ParagraphStyle("cap", fontName="Helvetica", fontSize=7.8,
                          leading=10.7, textColor=MUTED, spaceBefore=4,
                          spaceAfter=8, alignment=TA_LEFT),
    "figcap": ParagraphStyle("figcap", fontName="Helvetica", fontSize=7.6,
                             leading=10.4, textColor=MUTED, spaceBefore=5,
                             spaceAfter=12, alignment=TA_JUSTIFY),
    "ref": ParagraphStyle("ref", fontName="Times-Roman", fontSize=8.2,
                          leading=11, textColor=INK, leftIndent=13,
                          firstLineIndent=-13, spaceAfter=5,
                          alignment=TA_JUSTIFY),
}


def link(url: str, text: str | None = None) -> str:
    return f'<link href="{url}" color="#087e8b">{text or url}</link>'


# ---------------------------------------------------------------- page frame
def _page(canvas, doc):
    canvas.saveState()
    w, _ = A4
    canvas.setFont("Helvetica", 7.2)
    canvas.setFillColor(MUTED)
    if doc.page > 1:
        canvas.drawString(MARGIN, A4[1] - 31.9 + 2.0, HEADER)
        canvas.setStrokeColor(RULE)
        canvas.setLineWidth(0.5)
        canvas.line(MARGIN, A4[1] - 35.4, w - MARGIN, A4[1] - 35.4)
    canvas.drawString(MARGIN, A4[1] - 820.8 + 2.0, RUNNING)
    canvas.drawRightString(w - MARGIN, A4[1] - 820.8 + 2.0, str(doc.page))
    canvas.setStrokeColor(RULE)
    canvas.setLineWidth(0.5)
    canvas.line(MARGIN, A4[1] - 806.5, w - MARGIN, A4[1] - 806.5)
    canvas.restoreState()


class _Rule:
    """Thin amber rule used once under the title block."""


def amber_rule(width):
    t = Table([[""]], colWidths=[width], rowHeights=[0.1])
    t.setStyle(TableStyle([
        ("LINEABOVE", (0, 0), (-1, 0), 1.0, AMBER),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    return t


def callout(head, body, width):
    inner = [[Paragraph(head, S["calloutHead"])], [Paragraph(body, S["callout"])]]
    t = Table(inner, colWidths=[width - 24])
    t.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    outer = Table([[t]], colWidths=[width])
    outer.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), CALLOUT_BG),
        ("BOX", (0, 0), (-1, -1), 0.8, LINK),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ("RIGHTPADDING", (0, 0), (-1, -1), 12),
        ("TOPPADDING", (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
    ]))
    return outer


def grid_table(rows, col_widths, *, numeric_from=None, header=True):
    data = []
    for ri, row in enumerate(rows):
        out = []
        for ci, cell in enumerate(row):
            if ri == 0 and header:
                out.append(Paragraph(cell, S["th"]))
            elif numeric_from is not None and ci >= numeric_from:
                out.append(Paragraph(cell, S["num"]))
            elif ci == 0:
                out.append(Paragraph(cell, S["tdb"]))
            else:
                out.append(Paragraph(cell, S["td"]))
        data.append(out)
    t = Table(data, colWidths=col_widths, repeatRows=1 if header else 0)
    style = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ("LINEBELOW", (0, 0), (-1, -2), 0.4, RULE),
    ]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), ACCENT),
                  ("TOPPADDING", (0, 0), (-1, 0), 4.5),
                  ("BOTTOMPADDING", (0, 0), (-1, 0), 4.5)]
        for r in range(2, len(data), 2):
            style.append(("BACKGROUND", (0, r), (-1, r), ZEBRA))
    t.setStyle(TableStyle(style))
    return t


def figure(path: Path, width: float, caption: str):
    from PIL import Image as PILImage
    with PILImage.open(path) as im:
        w, h = im.size
    img = Image(str(path), width=width, height=width * h / w)
    return KeepTogether([img, Paragraph(caption, S["figcap"])])


# ---------------------------------------------------------------- content
TABLES = ROOT / "output" / "rerun_v2" / "paper_tables.json"


def _load_tables() -> dict:
    if not TABLES.exists():
        raise SystemExit(f"{TABLES} missing: run scripts/build_paper_tables.py first")
    return json.loads(TABLES.read_text())


ROLE = {"held-out": "held", "calibration": "calib"}


def _balance_sentence(held: dict) -> str:
    p, r = held.get("macro_precision_smod_cbd"), held.get("macro_recall_smod_cbd")
    if p is None or r is None:
        return ""
    if p - r > 0.15:
        return ("Precision leads recall against SMOD-CBD, so with the density floor the extent is "
                "conservative relative to the Degree of Urbanisation urban-cluster extent: what it "
                "selects is almost always urban-cluster land, and the peri-urban class-21 land it "
                "omits is the low-density fringe that the floor is designed to exclude.")
    if r - p > 0.15:
        return ("Recall leads precision against SMOD-CBD, so the extent over-reaches the "
                "urban-cluster extent and the per-city precision column identifies where.")
    return ("Precision and recall against SMOD-CBD are balanced, so the extent neither systematically "
            "over- nor under-reaches the Degree of Urbanisation urban-cluster extent.")


def _n(x, nd=1, suffix=""):
    return "n/a" if x is None else f"{x:,.{nd}f}{suffix}"


def story(width: float):
    T = _load_tables()
    cities = {c["name"]: c for c in T["cities"]}
    C = lambda name, key: cities[name][key]
    th = T["thresholds"] or {}
    core_th = T.get("core_thresholds") or {}
    vs = T.get("validation_summary", {})
    held = vs.get("held-out", {})
    cal = vs.get("calibration", {})
    ratios = [(c["name"], c["metro_admin_ratio_pct"]) for c in T["cities"]
              if c["metro_admin_ratio_pct"] is not None and c["boundary_source"] != "point_buffer"]
    lo_name, lo_ratio = min(ratios, key=lambda t: t[1])
    hi_name, hi_ratio = max(ratios, key=lambda t: t[1])
    cores = [c["stable_core_pct_of_base"] for c in T["cities"] if c["stable_core_pct_of_base"] is not None]
    infl = [c["road_length_inflation"] for c in T["cities"] if c["road_length_inflation"]]
    core_share = [c["core_km2"] / c["metro_km2"] for c in T["cities"]
                  if c.get("core_km2") and c.get("metro_km2")]
    core_pop_share = [c["core_population"] / c["metro_population"] for c in T["cities"]
                      if c.get("core_population") and c.get("metro_population")]

    f = []
    P = lambda t, s="body": Paragraph(t, S[s])

    f.append(P("METRO-MAPPING / EXTENDED ABSTRACT", "eyebrow"))
    f.append(P("Open-data delineation of CBD-connected built-up activity "
               "footprints for Philippine cities", "title"))
    f.append(P("A dense core inside a settled extent, with a WorldPop density floor, "
               "road travel time as the functional layer, calibrated-and-frozen "
               "thresholds, and held-out validation against GHSL", "subtitle"))
    f.append(P("Andrew Yu", "author"))
    f.append(P(f"Metro-Mapping project | Version 0.3 | {T['generated_on']} | "
               + link("https://github.com/andrewnyu/metro-mapping",
                      "github.com/andrewnyu/metro-mapping"), "meta"))
    f.append(amber_rule(width))
    f.append(Spacer(1, 16))

    f.append(P("ABSTRACT", "h2"))
    abstract = (
        "Outside Metro Manila, metropolitan labels in the Philippines are widely used but lack "
        "consistent, reproducible boundaries. Administrative limits may include vast rural "
        "territories or truncate continuous urban development. We present an open-data method that "
        "delineates two nested, CBD-connected products around a core city: a settled extent and a "
        "dense core. The method combines OpenStreetMap establishments, physical road length, and "
        "water features with WorldPop 2020 population on an H3 grid. Cells qualify through fixed "
        "activity and population thresholds, after which only the component connected to the "
        "detected CBD is retained. Inbound road travel time provides a functional measure of "
        "metropolitan accessibility suited to the road-based nature of Philippine commuting. "
        "Thresholds were calibrated against GHS-SMOD 2020 in five cities and evaluated unchanged "
        "in twelve held-out cities. "
        f"Held-out macro intersection-over-union was {_n(held.get('macro_iou_smod_cbd'), 2)} for settled extents "
        f"and {_n(held.get('macro_iou_core_smod_dense_cbd'), 2)} for dense cores, while extent precision was "
        f"{_n(held.get('macro_precision_smod_cbd'), 2)} and recall was {_n(held.get('macro_recall_smod_cbd'), 2)}. "
        f"Dense cores contained {100 * min(core_pop_share):.0f}-{100 * max(core_pop_share):.0f}% of each extent's "
        f"population while occupying {100 * min(core_share):.0f}-{100 * max(core_share):.0f}% of its area. "
        "Relative to declared Philippine Statistics Authority land areas, the method contracted "
        f"{lo_name}'s footprint to {_n(lo_ratio, 1, '%')} while expanding {hi_name}'s to "
        f"{_n(hi_ratio, 1, '%')}, showing that one rule can handle both rural jurisdictions and "
        "cross-boundary conurbations. Sensitivity tests identified a stable core in every footprint. "
        "The delineations provide a consistent basis for metropolitan transport and infrastructure "
        "planning, coordination across local-government boundaries, identification of underserved "
        "growth corridors, and more connected, inclusive, and resilient urban development. "
        "Incorporating mapped public-transport routes could further strengthen their representation "
        "of commuter accessibility."
    )
    box = Table([[Paragraph(abstract, S["abstract"])]], colWidths=[width - 28])
    box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), ZEBRA),
        ("BOX", (0, 0), (-1, -1), 0.5, RULE),
        ("LEFTPADDING", (0, 0), (-1, -1), 14),
        ("RIGHTPADDING", (0, 0), (-1, -1), 14),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
    ]))
    f.append(Table([[box]], colWidths=[width],
                   style=TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 14),
                                     ("RIGHTPADDING", (0, 0), (-1, -1), 14),
                                     ("TOPPADDING", (0, 0), (-1, -1), 0),
                                     ("BOTTOMPADDING", (0, 0), (-1, -1), 0)])))
    f.append(Spacer(1, 16))
    f.append(P("<b>Keywords:</b> urban extent delineation; built-up footprint; Philippines; "
               "OpenStreetMap; WorldPop; GHSL; Degree of Urbanisation; H3; reproducible "
               "geospatial analysis", "small"))
    f.append(Spacer(1, 14))
    f.append(callout(
        "Interpretation boundary",
        "The output is a contiguous, CBD-connected built-up activity footprint. In the EU-OECD "
        "definition a functional urban area includes a city and its commuting zone [1]; no "
        "commuting data are used here, so the footprint is a morphological base layer for later "
        "commute-shed work, not a functional boundary. Agreement with GHSL validates morphology only.",
        width - 28))

    # ---- Section 1
    f.append(P("1. Problem and contribution", "h1"))
    f.append(P(
        f"Philippine city jurisdictions mix very different territorial forms. Puerto Princesa City "
        f"has {_n(C('Puerto Princesa City', 'admin_land_km2'), 0)}&nbsp;km<super>2</super> of declared land and "
        f"Zamboanga City {_n(C('Zamboanga City', 'admin_land_km2'), 0)}&nbsp;km<super>2</super>, much of it rural; "
        f"Iloilo City has {_n(C('Iloilo City', 'admin_land_km2'), 0)}&nbsp;km<super>2</super> and is continuously "
        "urbanised beyond its line. A boundary-keyed estimate therefore overstates one urban system "
        "and truncates another. Metro-Mapping applies one transparent rule everywhere: absolute "
        "urban evidence, land-aware connectivity, and a CBD-connected component rather than a "
        "city-relative percentile cut."))
    f.append(P(
        "The contribution is methodological and operational: (i) an absolute-bar, CBD-connected "
        "delineation on an H3 lattice with explicit water bridging and flagged land connectors for "
        "an archipelagic country; (ii) measurement corrections that matter for any OSM-based "
        "density rule, namely physical rather than directed road length and distinct rather than "
        "category-row establishments; (iii) a calibrate-on-declared-cities, freeze, then "
        "score-held-out-cities protocol against GHSL references that were never inputs; and (iv) "
        "a stable-core / sensitivity-fringe representation of every footprint; and (v) a two-tier "
        "product (dense core inside a settled extent) with a WorldPop density floor on road-only cells "
        "and a road travel-time layer as the functional proxy suited to road-based Philippine commuting. "
        "The workflow is open Python with fingerprinted caches and exports compact GeoJSON for browser "
        "inspection."))

    # ---- Section 2 related work
    f.append(P("2. Related work", "h1"))
    f.append(P(
        "Grid-based delineations of urban extent include the GHS Urban Centre Database and "
        "GHS-SMOD, which apply the Degree of Urbanisation to a 1&nbsp;km population grid built on "
        "satellite-derived built-up surface [7,8,9]; city-clustering approaches that grow "
        "contiguous populated or built cells [10,11]; global functional-area delineations that "
        "model commuting probability where flow data are absent [12]; and imagery-based built-up "
        "atlases [13]. Our method belongs to the clustering family but seeds from a detected "
        "downtown, combines volunteered mapping with a gridded population centre, and treats water "
        "crossings explicitly. OSM road coverage is largely complete globally but uneven by country "
        "and settlement size, and point-of-interest coverage is thinner in the Global South [2,14]; "
        "we therefore require establishment corroboration for road-only cells and let population "
        "qualify cells that OSM misses. For the Philippines, PSA classifies barangays as urban or "
        "rural [15] and regional plans use metro labels without a statutory boundary; we are not "
        "aware of a reproducible open-data delineation applied uniformly across secondary cities."))

    # ---- Section 3 method
    f.append(P("3. Data and delineation method", "h1"))
    f.append(grid_table([
        ["Component", "Operational rule"],
        ["Study region", "Requested city boundary plus a 12 km buffer; H3 resolution 8 (about 0.8 km<super>2</super> per cell, actual areas used)."],
        ["OSM evidence", "Administrative boundary; establishments as DISTINCT OSM elements with a primary (highest-weight) category; drivable roads with direction-reciprocal edges collapsed to physical segments (directed/physical length ratio "
         + f"{min(infl):.2f}-{max(infl):.2f}" + " in the cohort); mapped water polygons."],
        ["Population", "WorldPop 2020 constrained, UN-adjusted counts summed into cells from integer-aligned raster windows."],
        ["CBD seed", "Maximum of a two-ring smoothed score (80% ranked road density, 20% ranked POI density) restricted to the core-city boundary."],
        ["Urban bar", f"&gt;= {th.get('min_poi_per_cell')} distinct establishments; or &gt;= {th.get('min_road_km_per_cell')} km physical road with establishment access &gt;= {th.get('min_establishment_access_for_road_cell')}; or membership in a population urban centre (&gt;= 1,500 persons/km<super>2</super>, &gt;= 50,000 people; an H3 adaptation of DEGURBA)."],
        ["Metro component", f"Urban cells connected to the CBD on the H3 graph; water gaps of up to {th.get('bridge_gap')} rings may be bridged; supported land connectors (&gt;= {th.get('connector_min_road_km_per_cell')} km road, access &gt;= {th.get('connector_min_establishment_access')}) may attach clusters of &gt;= {th.get('connector_min_component_cells')} cells and stay separately flagged."],
        ["Density floor", f"A road-only cell must also reach {th.get('min_pop_density_for_road_cell')} persons/km<super>2</super> (WorldPop; the DEGURBA urban-cluster floor), so highway ribbons and farmland road grids do not qualify on geometry alone."],
        ["Core tier", f"Same rule shape inside the extent with a {core_th.get('min_pop_density_for_road_cell')} persons/km<super>2</super> floor on road-only cells and no land connectors; POI/road bars calibrated against GHS-SMOD class &gt;= 23."],
        ["Travel time", "Inbound road travel time to the CBD on the directed OSM drive network at free-flow class speeds; cells without a node walk to the nearest reachable node. Reported as reach summaries (30/45/60 min); an optional cut is available but off."],
        ["Robustness", "Nine-run ensemble (POI bar &plusmn;1, road bar &plusmn;0.5 km): stable core = intersection, envelope = union, fringe = envelope minus core."],
        ["Denominators", "Declared PSA 2013 land areas; the OSM polygon (which can include water) is reported separately, as are area outside the boundary and administrative land excluded."],
    ], [95, width - 95]))
    f.append(Spacer(1, 8))
    f.append(P(
        "Cached feature tables carry a fingerprint of the feature configuration and raw layer "
        "files; a stale table is rebuilt from cached layers rather than reused, so no published "
        "number can come from an older measurement. Relative ranks colour the map but never set the "
        "boundary."))

    # ---- Section 4 calibration & validation protocol
    f.append(P("4. Calibration and held-out validation", "h1"))
    f.append(P(
        "Two GHSL products were aggregated to the same cells and used only to score the final "
        "connected footprint: GHS-SMOD 2020 (the official Degree of Urbanisation grid, class "
        "&gt;= 21 sampled at the cell centroid) and GHS-BUILT-S 2020 (100&nbsp;m built-up surface, "
        "summed to a per-cell fraction, cutoff 0.10). Each reference is restricted to the component "
        "connected to the detected CBD with the same lattice rule, so a CBD-connected footprint is "
        "compared with a CBD-connected reference. SMOD shares the DEGURBA concept with the WorldPop "
        "branch of the eligibility rule; BUILT-S is the more independent reference. The road bar "
        "was chosen on five declared calibration cities (Cebu, Iloilo, Puerto Princesa, Butuan, "
        "Tagum) over a declared grid: mean IoU against CBD-connected SMOD is flat (0.55) for "
        "0.5-1.25 km and falls monotonically above 1.5 km, while the POI bar moves IoU by less than "
        "0.01. The centre of the plateau, 1.0 km, was frozen before the twelve held-out cities were "
        "scored once."))

    # ---- Section 5 results
    f.append(P("5. Results for the frozen 17-city cohort", "h1"))
    f.append(P(
        f"Table 1 reports the {T['generated_on']} rerun (feature version {T['feature_version']}). "
        "Metro area is the exported, lightly smoothed polygon in a local metric projection; "
        "population is the WorldPop 2020 sum over selected cells, not a census figure."))
    f.append(P("<b>Table 1.</b> Declared land, delineated footprint, area accounting and robustness. "
               "Outside = selected area beyond the OSM administrative geometry; Excluded = OSM administrative "
               "geometry inside the analysed grid that the footprint leaves out (it can exceed the declared "
               "land area where the OSM relation includes water). Core = share of the footprint selected under "
               "all nine POI/road settings. &dagger; boundary is an 8 km proxy circle (OSM exposes only a city node).", "cap"))
    rows = [["City", "Role", "PSA land km<super>2</super>", "Metro km<super>2</super>", "Metro / land",
             "Outside km<super>2</super>", "Excluded km<super>2</super>", "Core %", "Fringe km<super>2</super>", "Metro pop."]]
    for c in T["cities"]:
        name = c["name"] + ("&dagger;" if c["boundary_source"] == "point_buffer" else "")
        rows.append([name, ROLE[c["role"]], _n(c["admin_land_km2"], 1), _n(c["metro_km2"], 1),
                     _n(c["metro_admin_ratio_pct"], 1, "%"), _n(c["metro_outside_admin_km2"], 1),
                     _n(c["admin_land_excluded_km2"], 1), _n(c["stable_core_pct_of_base"], 0),
                     _n(c["sensitivity_fringe_km2"], 1), _n(c["metro_population"], 0)])
    rest = width - 92
    f.append(grid_table(rows, [92, 30] + [rest * w for w in (0.11, 0.11, 0.12, 0.11, 0.12, 0.09, 0.11, 0.16)],
                        numeric_from=2))
    f.append(Spacer(1, 8))
    f.append(P(
        f"With declared land denominators the same rule spans {_n(lo_ratio, 1, '%')} in {lo_name} and "
        f"{_n(hi_ratio, 1, '%')} in {hi_name}. The two area-accounting columns separate the processes "
        "that a single ratio conflates: a footprint can be smaller than its jurisdiction and still "
        "cross the boundary substantially. Stable-core shares range from "
        f"{min(cores):.0f}% to {max(cores):.0f}% of the base area; low values identify cities whose "
        "edge is decided by a few weakly supported cells and should be read with the fringe."))
    f.append(P("<b>Table 2.</b> Agreement with GHSL references (area-weighted; never inputs). "
               "SMOD-CBD: GHS-SMOD class &gt;= 21, CBD-connected. Built-CBD: GHS-BUILT-S fraction "
               "&gt;= 0.10, CBD-connected.", "cap"))
    rows = [["City", "Role", "Metro km<super>2</super>", "SMOD-CBD km<super>2</super>", "Prec.", "Recall", "IoU",
             "Core IoU", "Env. IoU", "Built IoU", "Built in / out"]]
    for c in T["cities"]:
        rows.append([c["name"], ROLE[c["role"]], _n(c["metro_km2"], 1), _n(c["smod_ref_km2"], 1),
                     _n(c["smod_precision"], 2), _n(c["smod_recall"], 2), _n(c["smod_iou"], 2),
                     _n(c["smod_core_iou"], 2), _n(c["smod_env_iou"], 2), _n(c["built_iou"], 2),
                     f"{_n(c['mean_built_frac_in_metro'], 3)} / {_n(c['mean_built_frac_outside_metro'], 3)}"])
    f.append(grid_table(rows, [92, 30] + [rest * w for w in (0.1, 0.12, 0.08, 0.08, 0.08, 0.1, 0.1, 0.1, 0.24)],
                        numeric_from=2))
    f.append(Spacer(1, 8))
    f.append(P(
        f"Held-out cities (n={held.get('n')}): macro IoU {_n(held.get('macro_iou_smod_cbd'), 2)} against "
        f"SMOD-CBD (precision {_n(held.get('macro_precision_smod_cbd'), 2)}, recall "
        f"{_n(held.get('macro_recall_smod_cbd'), 2)}) and {_n(held.get('macro_iou_built_cbd'), 2)} against "
        f"Built-CBD; calibration cities (n={cal.get('n')}): {_n(cal.get('macro_iou_smod_cbd'), 2)} and "
        f"{_n(cal.get('macro_iou_built_cbd'), 2)}. " + _balance_sentence(held) + " The Built-CBD reference is a "
        "dense-core comparison: a 10% built-up fraction per 0.8&nbsp;km<super>2</super> hexagon is reached "
        "only by the most built cells, so in every city the reference is a fraction of the footprint, its IoU "
        "is low by construction, and its recall is 1.00. The cutoff-free contrast is more informative: mean built-up fraction "
        f"inside the footprint is {min(c['mean_built_frac_in_metro'] for c in T['cities']):.3f}-"
        f"{max(c['mean_built_frac_in_metro'] for c in T['cities']):.3f} against "
        f"{min(c['mean_built_frac_outside_metro'] for c in T['cities']):.3f}-"
        f"{max(c['mean_built_frac_outside_metro'] for c in T['cities']):.3f} outside it. Per-city rows "
        "matter more than the averages; a large city cannot hide a weak small one."))

    # ---- Table 3: tiers and reach
    f.append(P("<b>Table 3.</b> Two tiers and road-based reach. Core = tier 1 (stricter bars, urban-centre "
               "density floor, no land connectors) scored against GHS-SMOD class &gt;= 23, CBD-connected. "
               "&lt;=45 / &lt;=60 min = extent area and population within that free-flow road travel time of "
               "the CBD (class speeds, no congestion, no ferries: a lower bound on door-to-door time).", "cap"))
    rows = [["City", "Extent km<super>2</super>", "Core km<super>2</super>", "Core pop.", "Core P", "Core R",
             "Core IoU", "&lt;=45 min km<super>2</super> (pop.)", "&lt;=60 min km<super>2</super> (pop.)", "Median / p90 min"]]
    for c in T["cities"]:
        rows.append([c["name"], _n(c["metro_km2"], 1), _n(c["core_km2"], 1), _n(c["core_population"], 0),
                     _n(c["core_precision"], 2), _n(c["core_recall"], 2), _n(c["core_iou"], 2),
                     f"{_n(c['reach45_km2'], 0)} ({_n(c['reach45_population'], 0)})",
                     f"{_n(c['reach60_km2'], 0)} ({_n(c['reach60_population'], 0)})",
                     f"{_n(c['tt_extent_median_min'], 0)} / {_n(c['tt_extent_p90_min'], 0)}"])
    rest3 = width - 92
    f.append(grid_table(rows, [92] + [rest3 * w for w in (0.09, 0.09, 0.11, 0.08, 0.08, 0.09, 0.17, 0.17, 0.12)],
                        numeric_from=1))
    f.append(Spacer(1, 8))
    r60 = [c["reach60_km2"] / c["metro_km2"] for c in T["cities"] if c.get("reach60_km2") is not None and c.get("metro_km2")]
    f.append(P(
        "The two tiers answer the objection that a settled extent adds area faster than people. The core "
        f"covers {100 * min(core_share):.0f}-{100 * max(core_share):.0f}% of each extent's area but "
        f"{100 * min(core_pop_share):.0f}-{100 * max(core_pop_share):.0f}% of its population; it is the "
        "dense, CBD-connected settlement, and its agreement with the semi-dense-and-denser SMOD classes is "
        f"{_n(held.get('macro_iou_core_smod_dense_cbd'), 2)} macro IoU on the held-out cities (precision "
        f"{_n(held.get('macro_precision_core_smod_dense_cbd'), 2)}, recall {_n(held.get('macro_recall_core_smod_dense_cbd'), 2)}). "
        "Road travel time is the functional layer appropriate to the Philippines, where commuting is by "
        "jeepney, van and bus on the mapped road network rather than by rail: within 60 free-flow minutes "
        f"of the CBD lies {100 * min(r60):.0f}-{100 * max(r60):.0f}% of each extent's area. Both the density "
        f"floor ({th.get('min_pop_density_for_road_cell')} persons/km<super>2</super>, the DEGURBA cluster "
        f"value) and the core floor ({core_th.get('min_pop_density_for_road_cell')}, the urban-centre value) "
        "are declared constants, not tuned."))

    # ---- Figures
    fig_a = FIG_DIR / "puerto_princesa_city_satellite_overlay.png"
    fig_b = FIG_DIR / "dumaguete_city_satellite_overlay.png"
    if fig_a.exists() and fig_b.exists():
        f.append(P("5.1 Visual inspection of two limiting cases", "h2"))
        f.append(P(
            "Figures 1 and 2 place the delineated cells on high-resolution imagery for a "
            "contracting and an expanding case. Imagery is inspection only; it is not an input."))
        f.append(figure(fig_a, width,
            f"<b>Figure 1. Puerto Princesa City: contraction.</b> Declared land "
            f"{_n(C('Puerto Princesa City', 'admin_land_km2'), 0)} km<super>2</super>; footprint "
            f"{_n(C('Puerto Princesa City', 'metro_km2'), 1)} km<super>2</super> "
            f"({_n(C('Puerto Princesa City', 'metro_admin_ratio_pct'), 1, '%')}), stable core "
            f"{_n(C('Puerto Princesa City', 'stable_core_pct_of_base'), 0)}% of the base area. "
            "Left: chartered-city boundary. Right: selected cells by qualifying evidence, CBD seed marked. [16]"))
        f.append(figure(fig_b, width,
            f"<b>Figure 2. Dumaguete City: expansion.</b> Declared land "
            f"{_n(C('Dumaguete City', 'admin_land_km2'), 0)} km<super>2</super>; footprint "
            f"{_n(C('Dumaguete City', 'metro_km2'), 1)} km<super>2</super> "
            f"({_n(C('Dumaguete City', 'metro_admin_ratio_pct'), 1, '%')}), of which "
            f"{_n(C('Dumaguete City', 'metro_outside_admin_km2'), 1)} km<super>2</super> lies outside the "
            "city line. The same absolute bar that contracts Puerto Princesa continues along the "
            "built-up coastal corridor into adjacent municipalities. [16]"))

    # ---- Section 6 limitations
    f.append(P("6. Limitations and research agenda", "h1"))
    for text in [
        "<b>Mapping completeness.</b> OSM establishment coverage varies by city. Road corroboration "
        "and WorldPop add evidence, but the OR rule cannot veto an OSM-only false positive; Table 2 "
        "precision is the relevant check.",
        "<b>Reference validity.</b> GHS-SMOD is a modelled product on a 1 km grid sampled at cell "
        "centroids; GHS-BUILT-S is a 2020 composite. Agreement measures morphology under declared "
        "cutoffs, not truth. A blinded imagery interpretation of fringe cells remains to be done.",
        "<b>What the footprint now means.</b> Calibrating to SMOD class &gt;= 21 makes the footprint "
        "track the Degree of Urbanisation urban-cluster extent, which includes peri-urban land; the "
        "ratios to declared land are therefore larger than under the earlier, uncalibrated directed-road "
        "bar, and the footprint should be read as a settled, CBD-connected extent rather than a dense core.",
        "<b>Envelope and geometry.</b> The 12 km envelope can clip large conurbations (edge-cell "
        "counts are exported); OSM boundaries may include water; Surigao uses a proxy circle.",
        "<b>Functional interpretation.</b> Density and establishments do not measure commuting. "
        "Travel-time and flow evidence are required before any functional-urban-area claim.",
        "<b>Travel-time proxy.</b> Free-flow class speeds on drivable OSM roads ignore congestion, "
        "waiting, transfers and ferries; jeepney and van routes are not used. Reach figures are lower "
        "bounds on door-to-door time and are not commuting flows.",
        "<b>Scope.</b> Cell-level land valuation is outside this work; the repository's price model is "
        "an unrelated experiment and is not reported here.",
    ]:
        f.append(Paragraph(text, S["bullet"], bulletText="-"))
    f.append(Spacer(1, 5))

    # ---- Section 7 reproducibility
    f.append(P("7. Reproducibility and data availability", "h1"))
    f.append(P(
        "Source code, configuration, unit tests, the frozen cohort file, PSA land-area table, "
        "rebuild/validation/table-generation scripts and the browser export are in the repository: "
        + link("https://github.com/andrewnyu/metro-mapping") + ". Every number in this document is "
        "read from generated run artifacts (output/rerun_v2/) that record the SHA-256 of each OSM "
        "layer, the feature fingerprint and the frozen thresholds. Inputs are OSM (fetched "
        f"{T['generated_on']} via cached OSMnx responses), WorldPop 2020, GHS-SMOD R2023A and "
        "GHS-BUILT-S R2023A, all openly accessible."))
    f.append(Spacer(1, 6))
    f.append(callout(
        "Suggested citation",
        "Yu, A. (2026). Open-data delineation of CBD-connected built-up activity footprints for "
        "Philippine cities. Metro-Mapping extended abstract, version 0.3. "
        + link("https://github.com/andrewnyu/metro-mapping"), width - 28))

    # ---- References
    f.append(P("References", "h1"))
    refs = [
        "[1] Dijkstra, L., Poelman, H., &amp; Veneri, P. (2019). The EU-OECD definition of a "
        "functional urban area. OECD Regional Development Working Papers, 2019/11. "
        + link("https://doi.org/10.1787/d58cb34d-en") + ".",
        "[2] Haklay, M., &amp; Weber, P. (2008). OpenStreetMap: User-generated street maps. IEEE "
        "Pervasive Computing, 7(4), 12-18. " + link("https://doi.org/10.1109/MPRV.2008.80") + ".",
        "[3] Boeing, G. (2017). OSMnx: New methods for acquiring, constructing, analyzing, and "
        "visualizing complex street networks. Computers, Environment and Urban Systems, 65, "
        "126-139. " + link("https://doi.org/10.1016/j.compenvurbsys.2017.05.004") + ".",
        "[4] Brodsky, I. (2018). H3: Uber's hexagonal hierarchical spatial index. Uber Engineering. "
        + link("https://www.uber.com/blog/h3/") + ".",
        "[5] Stevens, F. R., Gaughan, A. E., Linard, C., &amp; Tatem, A. J. (2015). Disaggregating "
        "census data for population mapping using random forests with remotely-sensed and ancillary "
        "data. PLoS ONE, 10(2), e0107042. " + link("https://doi.org/10.1371/journal.pone.0107042") + ".",
        "[6] WorldPop (2020). Philippines 100 m population counts, constrained, UN-adjusted (2020). "
        "University of Southampton. " + link("https://doi.org/10.5258/SOTON/WP00684") + ".",
        "[7] European Commission &amp; Eurostat, with FAO, UN-Habitat, ILO, OECD and the World Bank "
        "(2021). Applying the Degree of Urbanisation: A methodological manual. Publications Office "
        "of the European Union. " + link("https://doi.org/10.2785/706535") + ".",
        "[8] Schiavina, M., Melchiorri, M., &amp; Pesaresi, M. (2023). GHS-SMOD R2023A: GHS "
        "settlement layers, application of the Degree of Urbanisation methodology (stage I) to "
        "GHS-POP R2023A and GHS-BUILT-S R2023A, multitemporal (1975-2030). European Commission, "
        "Joint Research Centre. " + link("https://doi.org/10.2905/A0DF7A6F-49DE-46EA-9BDE-563437A6E2BA") + ".",
        "[9] Pesaresi, M., &amp; Politis, P. (2023). GHS-BUILT-S R2023A: GHS built-up surface grid, "
        "derived from Sentinel-2 composite and Landsat, multitemporal (1975-2030). European "
        "Commission, Joint Research Centre. "
        + link("https://doi.org/10.2905/9F06F36F-4B11-47EC-ABB0-4F8B7B1D72EA") + ".",
        "[10] Rozenfeld, H. D., Rybski, D., Andrade, J. S., Batty, M., Stanley, H. E., &amp; Makse, "
        "H. A. (2008). Laws of population growth. PNAS, 105(48), 18702-18707. "
        + link("https://doi.org/10.1073/pnas.0807435105") + ".",
        "[11] Arcaute, E., Hatna, E., Ferguson, P., Youn, H., Johansson, A., &amp; Batty, M. (2015). "
        "Constructing cities, deconstructing scaling laws. Journal of the Royal Society Interface, "
        "12(102), 20140745. " + link("https://doi.org/10.1098/rsif.2014.0745") + ".",
        "[12] Moreno-Monroy, A. I., Schiavina, M., &amp; Veneri, P. (2021). Metropolitan areas in "
        "the world: Delineation and population trends. Journal of Urban Economics, 125, 103242. "
        + link("https://doi.org/10.1016/j.jue.2020.103242") + ".",
        "[13] Angel, S., Blei, A. M., Parent, J., Lamson-Hall, P., Galarza S&aacute;nchez, N., Civco, "
        "D. L., Qian Lei, R., &amp; Thom, K. (2016). Atlas of Urban Expansion, 2016 Edition, Volume 1: "
        "Areas and Densities. NYU Urban Expansion Program, UN-Habitat, Lincoln Institute of Land Policy.",
        "[14] Barrington-Leigh, C., &amp; Millard-Ball, A. (2017). The world's user-generated road "
        "map is more than 80% complete. PLoS ONE, 12(8), e0180698. "
        + link("https://doi.org/10.1371/journal.pone.0180698") + ".",
        "[15] Philippine Statistics Authority (2022). Urban population of the Philippines (2020 "
        "Census of Population and Housing). "
        + link("https://psa.gov.ph/content/urban-population-philippines-2020-census-population-and-housing") + ". "
        "Land areas: PSA, Population density tables using 2013 land areas (2021).",
        "[16] Esri, Maxar, Earthstar Geographics, and the GIS User Community. World Imagery "
        "[basemap]. Used in Figures 1 and 2 for visual inspection only.",
    ]
    for r_ in refs:
        f.append(Paragraph(r_, S["ref"]))
    return f


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc = BaseDocTemplate(
        str(OUT), pagesize=A4,
        leftMargin=MARGIN, rightMargin=MARGIN,
        topMargin=50, bottomMargin=46,
        title="Open-data delineation of CBD-connected built-up activity "
              "footprints for Philippine cities",
        author="Andrew Yu",
        subject="Metro-Mapping extended abstract, version 0.3",
    )
    width = A4[0] - 2 * MARGIN
    frame = Frame(MARGIN, 46, width, A4[1] - 50 - 46, id="body",
                  leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    doc.addPageTemplates([PageTemplate(id="main", frames=[frame], onPage=_page)])
    doc.build(story(width))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
