"""Add a Phase 4 section to the project journal."""
from pathlib import Path
from docx import Document
from docx.shared import Pt, RGBColor

doc = Document(Path("docs/PROJECT_JOURNAL.docx"))

# The doc already has a page break at the end from earlier command.
# We'll add Phase 4 content after the last paragraph (which is after the page break).
# Insert a heading
p = doc.add_paragraph()
p.style = doc.styles["Heading 1"]
run = p.add_run("7. Phase 4 - Geospatial Processing with Spark and Sedona")
run.bold = True

# Lead / Status / Deliverable
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

def set_cell_background(cell, hex_color):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tc_pr.append(shd)


def kv_para(document, label, value):
    p = document.add_paragraph()
    r1 = p.add_run(f"{label}: ")
    r1.bold = True
    p.add_run(value)
    p.paragraph_format.space_after = Pt(3)


def bullets(document, items):
    for item in items:
        p = document.add_paragraph(item, style="List Bullet")
        p.paragraph_format.space_after = Pt(2)


def numbered(document, items):
    for item in items:
        p = document.add_paragraph(item, style="List Number")
        p.paragraph_format.space_after = Pt(2)


def table(document, headers, rows):
    t = document.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.alignment = 1  # WD_TABLE_ALIGNMENT.CENTER
    hdr = t.rows[0].cells
    for i, header in enumerate(headers):
        hdr[i].text = ""
        run = hdr[i].paragraphs[0].add_run(header)
        run.bold = True
        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        run.font.size = Pt(9.5)
        set_cell_background(hdr[i], "1F3A5F")
    for r_index, row in enumerate(rows):
        cells = t.add_row().cells
        for i, value in enumerate(row):
            cells[i].text = ""
            run = cells[i].paragraphs[0].add_run(str(value))
            run.font.size = Pt(9)
            if r_index % 2 == 1:
                set_cell_background(cells[i], "E8EEF5")
    document.add_paragraph().paragraph_format.space_after = Pt(2)


def para(document, text, bold=False):
    p = document.add_paragraph()
    run = p.add_run(text)
    run.bold = bold
    p.paragraph_format.space_after = Pt(6)


doc.add_paragraph()  # blank line before heading

# Lead / Status / Deliverable
kv_para(doc, "Lead", "Person A")
kv_para(doc, "Status", "Complete")
kv_para(doc, "Deliverable", "Spark + Sedona job, MinIO outputs, validation script, geospatial_summary.json")

# Phase objective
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
bullets(doc, [
    "amazon_delivery.csv (43,739 rows, 16 cols) – already cleaned and synthetic layer in MinIO from Phase 3.",
    "Phase 3 outputs: cleaned CSV/Parquet, synthetic tables, validation report, MinIO inventory (14 objects, 150.22 MB).",
    "Spark/Sedona packages string and winutils setup already verified.",
])

# What was done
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
table(doc, ["Deliverable", "Location"], [
    ["Spark job", "spark/jobs/geospatial_processing.py"],
    ["Spark utils", "spark/utils/spark_session.py"],
    ["Validation script", "scripts/validate_geospatial.py"],
    ["Geospatial summary JSON", "data/generated/geospatial/geospatial_summary.json"],
    ["MinIO outputs (parquet + json)", "s3a://processed/geospatial/"],
    ["Journal entry", "docs/PROJECT_JOURNAL.docx (Phase 4 section added)"],
])

# Handover to Phase 5
doc.add_paragraph()
run = doc.add_paragraph().add_run("Handover to Phase 5")
run.bold = True
doc.add_paragraph(
    "Phase 5 (Feature engineering and machine learning) will read the geospatial outputs from MinIO, "
    "join the attempt_failure label to attempt_spatial_features, and proceed to model training. "
    "The validation script and summary JSON provide the contract for those reads."
)

# Save
doc.save(Path("docs/PROJECT_JOURNAL.docx"))
print("Phase 4 section added to journal.")
