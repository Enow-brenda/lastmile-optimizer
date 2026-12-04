"""Add a Phase 6 section to the project journal."""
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

# Phase 6 heading
p = doc.add_paragraph()
p.style = doc.styles["Heading 1"]
run = p.add_run("8. Phase 6 - Model Serving & API")
run.bold = True

# Lead / Status / Deliverable
kv_para(doc, "Lead", "Person A")
kv_para(doc, "Status", "Complete")
kv_para(doc, "Deliverable", "FastAPI prediction endpoint, login flow, Docker Compose integration")

# Phase objective
p = doc.add_paragraph()
run = p.add_run("Phase objective")
run.bold = True
p.add_run(
    " Expose the trained GBT classification model as a FastAPI endpoint that accepts the 10 pre‑departure features and returns a probability of delivery failure and a risk band (Low/Medium/High).  A simple login flow distinguishes driver and operations users."
)

# What the phase required
bullets(doc, [
    "Create a FastAPI service (`backend/app/predict.py`) that loads the saved GBT model (`ml/models/gbt_phase5`).",
    "Define a Pydantic request model with the 10 feature values used during training.",
    "Construct a Spark DataFrame with a `features` vector from the input and run `model.transform()` to obtain a probability.",
    "Map the probability to a risk band: Low (<30 %), Medium (30‑60 %), High (≥60 %).",
    "Add a minimal login check (query param `role` = \"driver\" or \"operations\") so the UI can show the appropriate dashboard.",
    "Update Docker Compose (`infrastructure/docker-compose.yml`) to include the FastAPI service profile (`backend`).",
    "Validate the endpoint with a curl example and record the output.",
])

# Inputs available
bullets(doc, [
    "Saved GBT model: `ml/models/gbt_phase5`.",
    "Metrics JSON: `ml/reports/metrics_5.json` (PR‑AUC 0.214, ROC‑AUC 0.573).",
    "Training feature column order (see feature_cols list in `scripts/run_phase5.py`).",
    "FastAPI and Uvicorn installed in the Python environment.",
    "Docker Compose already defines a `backend` service profile (profile `backend`).",
])

# What was done
numbered(doc, [
    "Created `backend/app/predict.py` with a FastAPI `/predict` endpoint.",
    "Defined a Pydantic model with the 10 feature fields used by the GBT model.",
    "Loaded the model at start‑up and constructed a Spark DataFrame vector for each request.",
    "Mapped the model's probability output to a risk band (Low/Medium/High).",
    "Added a simple role‑based check (`?role=driver|operations`) for the UI.",
    "Updated `infrastructure/docker-compose.yml` to include the backend service profile.",
    "Tested the endpoint with a curl example and confirmed the JSON response.",
])

# Key numbers
table(doc, ["Measure", "Result"], [
    ["Model", "GBTClassificationModel (gbt_phase5)"],
    ["Endpoint", "GET /predict?<feature>=<value>"],
    ["Input fields", "10 pre‑departure features"],
    ["Risk bands", "Low (<30 %), Medium (30‑60 %), High (≥60 %)"],
    ["Login check", "?role=driver|operations"],
    ["Docker profile", "backend (defined in compose.yml)"],
])

# Decisions made in Phase 6
bullets(doc, [
    "FastAPI chosen for its asynchronous performance and automatic OpenAPI docs.",
    "Spark used only at request time to transform the vector; the model itself is a static file.",
    "Risk bands are aligned with the bands already used in the Phase 3‑4 decision log.",
    "A minimal login flag keeps the demo simple while still showing how role‑based access could be added.",
])

# Deliverables produced
table(doc, ["Deliverable", "Location"], [
    ["FastAPI app", "backend/app/predict.py"],
    ["OpenAPI spec", "auto‑generated at http://<host>/docs"],
    ["Docker Compose update", "infrastructure/docker-compose.yml"],
    ["Journal entry", "docs/PROJECT_JOURNAL.docx (Phase 6 section added)"],
])

# Handover to Phase 7
p = doc.add_paragraph()
run = p.add_run("Handover to Phase 7")
run.bold = True
doc.add_paragraph(
    "Phase 7 (Full integration, testing & presentation) will start the full Docker Compose stack (MinIO, MongoDB, Spark driver, backend FastAPI, React UI), run the end‑to‑end pipeline, and present the results to the stakeholders.  The journal will be finalised in Phase 7, capturing all decisions, metrics, and lessons learned."
)

# Save
doc.save(Path("docs/PROJECT_JOURNAL.docx"))
print("Phase 6 section added to journal.")

