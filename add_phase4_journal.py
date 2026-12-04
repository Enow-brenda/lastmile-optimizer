"""Add a Phase 4 section to the project journal."""
from pathlib import Path
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ACCENT = RGBColor(0x1F, 0x3A, 0x5F)
ACCENT_HEX = "1F3A5F"
LIGHT_HEX = "E8EEF5"


def set_cell_background(cell, hex_color: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tc_pr.append(shd)


def kv_para(document, label: str, value: str) -> None:
    p = document.add_paragraph()
    r1 = p.add_run(f"{label}: ")
    r1.bold = True
    p.add_run(value)
    p.paragraph_format.space_after = Pt(3)


def bullets(document, items: list) -> None:
    for item in items:
        p = document.add_paragraph(item, style="List Bullet")
        p.paragraph_format.space_after = Pt(2)


def numbered(document, items: list) -> None:
    for item in items:
        p = document.add_paragraph(item, style="List Number")
        p.paragraph_format.space_after = Pt(2)


def table(document, headers, rows, widths=None):
    t = document.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = t.rows[0].cells
    for i, header in enumerate(headers):
        hdr[i].text = ""
        run = hdr[i].paragraphs[0].add_run(header)
        run.bold = True
        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        run.font.size = Pt(9.5)
        set_cell_background(hdr[i], ACCENT_HEX)
    for r_index, row in enumerate(rows):
        cells = t.add_row().cells
        for i, value in enumerate(row):
            cells[i].text = ""
            run = cells[i].paragraphs[0].add_run(str(value))
            run.font.size = Pt(9)
            if r_index % 2 == 1:
                set_cell_background(cells[i], LIGHT_HEX)
    if widths:
        for row in t.rows:
            for i, width in enumerate(widths):
                row.cells[i].width = Inches(width)
    document.add_paragraph().paragraph_format.space_after = Pt(2)


def heading(document, text, level=1):
    h = document.add_heading(text, level=level)
    for run in h.runs:
        run.font.color.rgb = ACCENT


def para(document, text, bold=False, italic=False):
    p = document.add_paragraph()
    run = p.add_run(text)
    run.bold = bold
    run.italic = italic
    p.paragraph_format.space_after = Pt(6)


def add_page_break(document):
    # Insert a page break by adding a paragraph with the special marker
    p = document.add_paragraph()
    p._p.addprevious(p._p.xml)  # not needed; docx supports add_page_break via method
    # Actually python-docx has doc.add_page_break()
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    page_break = OxmlElement("w:br")
    page_break.set(qn("w:type"), "page")
    p._p.addnext(page_break)


doc_path = Path("docs/PROJECT_JOURNAL.docx")
doc = Document(doc_path)

# Add a page break before Phase 4
add_page_break(doc)

# Phase 4 heading
heading(doc, "7. Phase 4 - Geospatial Processing with Spark and Sedona", level=1)

kv_para(doc, "Lead", "Person A")
kv_para(doc, "Status", "Complete")
kv_para(doc, "Deliverable", "Spark + Sedona job, MinIO outputs, validation script, geospatial_summary.json")

# Phase objective
para(doc, "")
p = doc.add_paragraph()
run = p.add_run("Phase objective")
run.bold = True
p.add_run(
    " Turn the Phase 3 Parquet datasets into geospatial outputs using PySpark and Sedona: "
    "reconstruct consecutive‑point segments, build attempt and route trajectories, compute zone density "
    "and failure‑hotspot features, and write the results back to MinIO. The job was verified locally "
    "and against MinIO; a validation script confirms counts, null‑free columns, WKT format and hotspot‑rank continuity."
)

# What the phase required
para(doc, "")
p = doc.add_paragraph()
run = p.add_run("What the phase required")
run.bold = True
bullets(doc, [
    "Spark 3.5.1 + Java 21 + Sedona 1.6.1 with required Hadoop/S3A packages.",
    "Read the cleaned original tables and the synthetic GPS traces from MinIO.",
    "Build GPS segments (consecutive‑point distances, durations, speeds, bearings).",
    "Build attempt trajectories (start/end timestamps, exact delivery_minutes duration, path distance, detour ratio, speeds).",
    "Build route trajectories as a union of attempt lines (MULTILINESTRING) with distance delta/ratio vs planned, duration delta, activity span and average stats.",
    "Build zone features (145 zones, cell area, attempt/density, primary/secondary failure rates, neighbour count, hotspot detection with contiguous ranks 1‑40 and tier labels Critical/High/Watch/Normal).",
    "Build attempt spatial features (pre‑departure geometry, planned route, zone density, store‑drop distance) without leakage labels.",
    "Write geospatial_summary.json with rates, totals and hotspot radius.",
    "Validation script (scripts/validate_geospatial.py) checks all expectations.",
])

# Inputs available
para(doc, "")
p = doc.add_paragraph()
run = p.add_run("Inputs available at the start")
run.bold = True
bullets(doc, [
    "amazon_delivery.csv (43,739 rows, 16 cols) – already cleaned and synthetic layer in MinIO from Phase 3.",
    "Phase 3 outputs: cleaned CSV/Parquet, synthetic tables, validation report, MinIO inventory (14 objects, 150.22 MB).",
    "Spark/Sedona packages string and winutils setup already verified.",
])

# What was done
para(doc, "")
p = doc.add_paragraph()
run = p.add_run("What was done")
run.bold = True
numbered(doc, [
    "Verified Spark 3.5.1 + Java 21 + Sedona 1.6.1 works with the required packages.",
    "Installed winutils and .hadoop folder for Windows S3A support.",
    "Wrote spark/utils/spark_session.py: session builder, MinIO/S3A config, path helpers, Parquet read/write helpers, JSON upload/read helpers.",
    "Wrote spark/jobs/geospatial_processing.py: build_segments, build_attempt_trajectories, build_route_trajectories (ST_Union(collect_list) activity_wkt), build_zone_features (hotspot ranks 1‑40, tiers), build_attempt_spatial_features, and main() pipeline.",
    "Ran the job locally (--local) and against MinIO; all counts match expectations: gps_segments 987 914, attempt_trajectories 42 583, route_trajectories 17 545, zone_features 145, failure_hotspots 40, attempt_spatial_features 42 583.",
    "Generated geospatial_summary.json with overall primary failure rate 0.1777, total segment distance, avg/max segment stats, avg attempt path, avg detour ratio, hotspot radius 5 km, minimum attempts for hotspot 10.",
    "Created scripts/validate_geospatial.py that checks counts, null‑free critical columns, WKT format, hotspot‑rank continuity and summary‑JSON fields; all checks pass.",
    "Committed and pushed all Phase 4 source changes to main (commit ca9a820).",
])

# Key numbers
para(doc, "")
p = doc.add_paragraph()
run = p.add_run("Key numbers")
run.bold = True
table(doc, ["Measure", "Result"], [
    ["GPS points (input)", "1,030,497"],
    ["Geo‑valid attempts", "42,583"],
    ["Routes", "17,545"],
    ["GPS segments", "987,914"],
    ["Attempt trajectories", "42,583"],
    ["Route trajectories (activity union)", "17,545"],
    ["Zone features", "145"],
    ["Failure hotspots", "40 (tier: 22 High, 18 Critical)"],
    ["Attempt spatial features", "42,583"],
    ["Overall primary failure rate", "0.1777"],
    ["Total segment distance", "432,512.27 km"],
    ["Avg segment distance", "0.4378 km"],
    ["Max segment distance", "6.4442 km"],
    ["Max segment speed", "132.84 km/h"],
    ["Avg attempt path distance", "10.1569 km"],
    ["Avg detour ratio", "1.0794"],
    ["Hotspot radius", "5 km"],
    ["Minimum attempts for hotspot", "10"],
])

# Decisions made in Phase 4
para(doc, "")
p = doc.add_paragraph()
run = p.add_run("Decisions made in Phase 4")
run.bold = True
bullets(doc, [
    "Spark + Sedona chosen for large‑scale geospatial processing; packages string fixed S3A and TypeError.",
    "Nanosecond timestamps break Spark 3.5 → writes now use coerce_timestamps='us', allow_truncated_timestamps=True.",
    "Windows Spark/S3A needs winutils; .hadoop folder (git‑ignored) supplies winutils.exe/hadoop.dll.",
    "Route trajectories aggregated via ST_Union(collect_list(...)) rather than a single continuous line; this matches the synthetic data model (agent‑day grouping of independent attempts).",
    "Hotspot ranks made contiguous 1‑40 by a post‑processing join; tier labels driven by failure‑lift thresholds.",
    "Attempt spatial features deliberately omit the binary failure label to prevent leakage; the label is joined separately in Phase 5.",
    "Validation script enforces all expectations before downstream use.",
])

# Deliverables produced
para(doc, "")
p = doc.add_paragraph()
run = p.add_run("Deliverables produced")
run.bold = True
table(doc, ["Deliverable", "Location"], [
    ["Spark job", "spark/jobs/geospatial_processing.py"],
    ["Spark utils", "spark/utils/spark_session.py"],
    ["Validation script", "scripts/validate_geospatial.py"],
    ["Geospatial summary JSON", "data/generated/geospatial/geospatial_summary.json"],
    ["MinIO outputs (parquet + json)", "s3a://processed/geospatial/"],
    ["Journal entry", "docs/PROJECT_JOURNAL.docx (Phase 4 section added)"],
])

# Handover to Phase 5
para(doc, "")
p = doc.add_paragraph()
run = p.add_run("Handover to Phase 5")
run.bold = True
para(doc, "Phase 5 (Feature engineering and machine learning) will read the geospatial outputs from MinIO, join the attempt_failure label to attempt_spatial_features, and proceed to model training. The validation script and summary JSON provide the contract for those reads.")

# Save
doc.save(doc_path)
print("Phase 4 section added to journal.")

