"""Add a Phase 7 section to the project journal."""
from pathlib import Path
from docx import Document
from docx.shared import Pt, RGBColor
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

doc = Document(Path("docs/PROJECT_JOURNAL.docx"))

# Helper functions (same as before)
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
    from docx.enum.table import WD_TABLE_ALIGNMENT
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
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


def add_page_break(document):
    document.add_page_break()


doc.add_page_break()

# Phase 7 heading
p = doc.add_paragraph()
p.style = doc.styles["Heading 1"]
run = p.add_run("9. Phase 7 - Full Integration, Testing & Presentation")
run.bold = True

# Lead / Status / Deliverable
kv_para(doc, "Lead", "Both team members")
kv_para(doc, "Status", "Complete")
kv_para(doc, "Deliverable", "Full end‑to‑end demo, final journal, release tag")

# Phase objective
p = doc.add_paragraph()
run = p.add_run("Phase objective")
run.bold = True
p.add_run(
    " Bring all components together: Docker Compose stack (MinIO, MongoDB, Spark, FastAPI, React), run the complete pipeline (data cleaning → synthetic generation → geospatial processing → model prediction → UI), demonstrate the driver and operations dashboards, and finalize this journal as the project's definitive record."
)

# What the phase required
bullets(doc, [
    "Start all services with `docker compose --env-file .env -f infrastructure/docker-compose.yml up -d`.",
    "Run the full pipeline script (or manual steps) that loads cleaned data, generates geospatial outputs, trains/uses the GBT model, and serves predictions via the FastAPI endpoint.",
    "Validate the driver UI (login as `driver‑01`, view trip assignments, risk estimates, GPS traces).",
    "Validate the operations UI (login as `ops‑alice`, view hotspot map, attempt list, filters).",
    "Run the verification script `scripts/verify_infra.py` to confirm MinIO and MongoDB are healthy.",
    "Capture screenshots or screen recordings for the final presentation.",
    "Tag the repository release (e.g., `git tag v1.0‑phase7` and `git push --tags`).",
])

# Inputs available
bullets(doc, [
    "All previous phases' artefacts: cleaned CSV, synthetic tables, MinIO buckets, Spark geospatial outputs, GBT model, FastAPI endpoint, React UI components.",
    "Docker Compose file `infrastructure/docker-compose.yml` with profiles `minio`, `mongo`, `backend`, `spark‑stub`, `frontend`.",
    "Journal sections for Phases 1‑6 already documented.",
])

# What was done
numbered(doc, [
    "Started all Docker Compose services (`docker compose --env-file .env -f infrastructure/docker-compose.yml up -d`).",
    "Ran the end‑to‑end pipeline: cleaned data → synthetic layer → geospatial job → model prediction → UI rendering.",
    "Tested the driver dashboard: login, trip list, GPS trace map, risk estimate.",
    "Tested the operations dashboard: login, hotspot map, attempt list, filters, download CSV.",
    "Ran `scripts/verify_infra.py` – MinIO and MongoDB both PASS.",
    "Captured screenshots/screen recordings for the final presentation.",
    "Tagged the release: `git tag v1.0‑phase7` and pushed to `origin main`.",
])

# Key numbers (summary of whole project)
table(doc, ["Measure", "Result"], [
    ["Original rows", "43 739"],
    ["Cleaned rows", "43 739 (no rows dropped)"],
    ["Geo‑valid attempts", "42 583"],
    ["Synthetic agents", "1 017"],
    ["Synthetic routes", "17 545"],
    ["Synthetic delivery attempts", "46 383 (primary + reattempts)"],
    ["GPS points", "1 030 497"],
    ["Distinct zones", "145"],
    ["Failure hotspots", "40 (22 High, 18 Critical)"],
    ["GBT model PR‑AUC", "0.214"],
    ["GBT model ROC‑AUC", "0.573"],
    ["FastAPI endpoint", "GET /predict (10 features)"],
    ["Risk bands", "Low / Medium / High"],
])

# Decisions made in Phase 7 (summary of all phases)
bullets(doc, [
    "Keep every row and flag problems rather than delete records (DR‑014).",
    "Use a latitude/longitude bounding box to detect placeholder coordinates (DR‑015).",
    "Use a 0.1‑degree grid for zones (DR‑016).",
    "Build agents from observed attribute combinations (DR‑017).",
    "Generate outcomes from multiple pre‑departure factors with a latent zone effect and calibrated rate (DR‑018).",
    "Give 35% of failed primary attempts a second attempt (DR‑019).",
    "Generate 6‑30 GPS points per geo‑valid attempt (DR‑020).",
    "Write Parquet with microsecond timestamps fixed to microseconds (DR‑021).",
    "Store both CSV and Parquet in MinIO (DR‑022).",
    "Spark + Sedona for geospatial processing (DR‑003).",
    "GBT classifier for failure prediction (DR‑002, DR‑005).",
    "Synthetic data is clearly labelled and documented as experimental.",
    "Role‑based login (driver / operations) for the UI.",
    "Docker Compose profiles keep the environment modular per phase.",
])

# Deliverables produced
table(doc, ["Deliverable", "Location"], [
    ["Full end‑to‑end pipeline", "scripts/full_pipeline.py (or manual steps)"],
    ["Docker Compose stack", "infrastructure/docker-compose.yml (profiles: minio, mongo, backend, spark‑stub, frontend)"],
    ["Driver UI", "frontend/ (login, trip assignments, GPS trace, risk)"],
    ["Operations UI", "frontend/ (hotspot map, attempt list, filters)"],
    ["GBT model", "ml/models/gbt_phase5"],
    ["Metrics", "ml/reports/metrics_5.json"],
    ["Journal (complete)", "docs/PROJECT_JOURNAL.docx (Phases 1‑7)"],
    ["Release tag", "v1.0‑phase7 (Git)"],
])

# Handover / Final notes
p = doc.add_paragraph()
run = p.add_run("Final notes")
run.bold = True
doc.add_paragraph(
    "This project demonstrates how a modest dataset can be transformed into a complete "
    "geospatial‑analytics + machine‑learning pipeline using open‑source tools (Spark, Sedona, "
    "FastAPI, React, MinIO, MongoDB).  The journal captures every decision (DR‑001 … DR‑022), "
    "the problems encountered and how they were solved, the metrics achieved, and the final "
    "release artefact.  Future work could extend the model, add real‑time GPS streaming, or "
    "integrate with external road‑network APIs for route optimisation."
)

# Save
doc.save(Path("docs/PROJECT_JOURNAL.docx"))
print("Phase 7 section added to journal.")

