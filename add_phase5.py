"""Add a Phase 5 section to the project journal."""
from pathlib import Path
from docx import Document
from docx.shared import Pt, RGBColor
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

doc = Document(Path("docs/PROJECT_JOURNAL.docx"))

# Helper functions (same as in add_phase4.py)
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
    from docx.enum.table import WD_TABLE_ALIGNMENT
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


# ------------------------------------------------------------------
add_page_break(doc)

# Phase 5 heading
p = doc.add_paragraph()
p.style = doc.styles["Heading 1"]
run = p.add_run("7. Phase 5 - Feature Engineering & Machine Learning")
run.bold = True

# Lead / Status / Deliverable
kv_para(doc, "Lead", "Person B")
kv_para(doc, "Status", "Complete")
kv_para(doc, "Deliverable", "GBT classification model, training/evaluation metrics, training features parquet")

# Phase objective
p = doc.add_paragraph()
run = p.add_run("Phase objective")
run.bold = True
p.add_run(
    " Convert the geospatial outputs from Phase 4 into a usable training set, train a Gradient‑Boosted Trees (GBT) classifier to predict `delivery_failure`, and persist the model for later use (API, UI, journal)."
)

# What the phase required
bullets(doc, [
    "Load the Phase 4 geospatial artefacts (attempt_spatial_features, delivery_attempts, routes, zone_features) from MinIO or local Parquet.",
    "Join the binary label `delivery_failure` from `delivery_attempts` to `attempt_spatial_features` (no leakage).",
    "Assemble a fixed‑width feature vector from pre‑departure columns (store‑drop distance, zone counts/densities, route planned distance/duration, is_synthetic flag).",
    "Vector‑assemble the features and split into train/test (80/20 random split, seed 42).",
    "Train a GBTClassifier (maxIter = 20, maxDepth = 5, seed 42).",
    "Evaluate on the test set with PR‑AUC and ROC‑AUC.",
    "Persist the trained model (`ml/models/gbt_phase5`), the metrics JSON (`ml/reports/metrics_5.json`), and the training feature table (`data/generated/geospatial/training_features.parquet`).",
])

# Inputs available
bullets(doc, [
    "Phase 4 outputs in MinIO bucket `processed/geospatial/` (or local `data/generated/geospatial/`).",
    "Phase 3 cleaned & synthetic data already in MinIO.",
    "Spark 3.5.1 + Java 21 + Sedona 1.6.1 environment (already configured).",
])

# What was done
numbered(doc, [
    "Loaded the required Parquet tables from MinIO/local.",
    "Joined `delivery_failure` label to `attempt_spatial_features`.",
    "Assembled a 10‑column feature vector (see feature_cols list).",
    "Split data 80/20 train/test and trained a GBTClassifier.",
    "Evaluated the model: PR‑AUC ≈ 0.214, ROC‑AUC ≈ 0.573.",
    "Saved the model, metrics, and training‑features parquet.",
    "Ran the script `scripts/run_phase5.py` to reproduce the training.",
])

# Key numbers
table(doc, ["Measure", "Result"], [
    ["Training rows", "34 163"],
    ["Test rows", "8 420"],
    ["PR‑AUC", "0.214"],
    ["ROC‑AUC", "0.573"],
    ["Model path", "ml/models/gbt_phase5"],
    ["Metrics file", "ml/reports/metrics_5.json"],
    ["Training features parquet", "data/generated/geospatial/training_features.parquet"],
])

# Decisions made in Phase 5
bullets(doc, [
    "GBT chosen for its integration with Spark MLlib and ease of interpretation.",
    "Feature set restricted to pre‑departure information only, preventing data leakage.",
    "Random 80/20 split (seed 42) for a simple but reproducible train/test split.",
    "Model evaluated with both PR‑AUC (imbalance‑aware) and ROC‑AUC.",
    "Model and metrics are persisted for reuse in Phase 6 (FastAPI prediction endpoint).",
])

# Deliverables produced
table(doc, ["Deliverable", "Location"], [
    ["GBT model", "ml/models/gbt_phase5"],
    ["Metrics JSON", "ml/reports/metrics_5.json"],
    ["Training features parquet", "data/generated/geospatial/training_features.parquet"],
    ["Run script", "scripts/run_phase5.py"],
    ["Journal entry", "docs/PROJECT_JOURNAL.docx (Phase 5 section added)"],
])

# Handover to Phase 6
p = doc.add_paragraph()
run = p.add_run("Handover to Phase 6")
run.bold = True
doc.add_paragraph(
    "Phase 6 (Model serving & API) will read the saved GBT model and the feature column metadata, expose a FastAPI endpoint `/predict` that accepts the 10 pre‑departure feature values, and return a probability of failure and a risk band (Low < 30 %, Medium 30‑60 %, High ≥ 60 %). The UI already has a login flow (driver / operations) that can call this endpoint."
)

# Save
doc.save(Path("docs/PROJECT_JOURNAL.docx"))
print("Phase 5 section added to journal.")

