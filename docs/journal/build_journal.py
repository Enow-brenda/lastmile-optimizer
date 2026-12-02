"""Generate the LastMile Optimizer project journal as a Word document.

Run from the repository root or anywhere:
    python docs/journal/build_journal.py

The script keeps the journal content in one place and regenerates
docs/PROJECT_JOURNAL.docx. Update the CONTENT sections as each phase completes.
"""

from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "docs" / "PROJECT_JOURNAL.docx"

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


def add_page_number(paragraph) -> None:
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.append(begin)
    run._r.append(instr)
    run._r.append(end)


def title(document: Document, text: str, size: int = 34) -> None:
    p = document.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(text)
    run.bold = True
    run.font.size = Pt(size)
    run.font.color.rgb = ACCENT


def subtitle(document: Document, text: str, size: int = 15) -> None:
    p = document.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(text)
    run.italic = True
    run.font.size = Pt(size)
    run.font.color.rgb = RGBColor(0x55, 0x55, 0x55)


def para(document: Document, text: str, bold: bool = False, italic: bool = False) -> None:
    p = document.add_paragraph()
    run = p.add_run(text)
    run.bold = bold
    run.italic = italic
    p.paragraph_format.space_after = Pt(6)


def bullets(document: Document, items: list[str]) -> None:
    for item in items:
        p = document.add_paragraph(item, style="List Bullet")
        p.paragraph_format.space_after = Pt(2)


def numbered(document: Document, items: list[str]) -> None:
    for item in items:
        p = document.add_paragraph(item, style="List Number")
        p.paragraph_format.space_after = Pt(2)


def table(document: Document, headers: list[str], rows: list[list[str]], widths=None) -> None:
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


def heading(document: Document, text: str, level: int = 1) -> None:
    h = document.add_heading(text, level=level)
    for run in h.runs:
        run.font.color.rgb = ACCENT


def kv_para(document: Document, label: str, value: str) -> None:
    p = document.add_paragraph()
    r1 = p.add_run(f"{label}: ")
    r1.bold = True
    p.add_run(value)
    p.paragraph_format.space_after = Pt(3)


def build() -> None:
    doc = Document()

    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.5)
    normal.paragraph_format.space_after = Pt(4)
    normal.paragraph_format.line_spacing = 1.08

    section = doc.sections[0]
    section.top_margin = Inches(0.9)
    section.bottom_margin = Inches(0.9)
    section.left_margin = Inches(0.9)
    section.right_margin = Inches(0.9)

    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fr = footer.add_run("LastMile Optimizer - Project Implementation Journal - Page ")
    fr.font.size = Pt(8)
    fr.font.color.rgb = RGBColor(0x66, 0x66, 0x66)
    add_page_number(footer)

    # ------------------------------------------------------------------ cover
    doc.add_paragraph().paragraph_format.space_after = Pt(80)
    title(doc, "LastMile Optimizer")
    subtitle(doc, "Project Implementation Journal")
    subtitle(doc, "Geospatial Analytics and Machine Learning for Last-Mile Delivery", 12)
    doc.add_paragraph().paragraph_format.space_after = Pt(40)

    info_rows = [
        ["Document", "Project implementation and decision journal"],
        ["Version", "0.3 (Phase 3 complete)"],
        ["Status", "Phases 1-3 documented; Phase 4 ready to start"],
        ["Project type", "Geospatial analytics and machine learning"],
        ["Team", "Person A (infrastructure and geospatial) / Person B (data and machine learning)"],
        ["Last updated", "2026-12-02"],
    ]
    table(doc, ["Field", "Detail"], info_rows, widths=[1.5, 4.5])

    doc.add_paragraph()
    subtitle(doc, "How to use this document", 12)
    para(
        doc,
        "This journal records the project phase by phase. For every phase it states "
        "what the phase required, what the team actually did, the decisions taken and "
        "why, the problems encountered and how they were solved, the deliverables "
        "produced, how to reproduce and verify the work, and the talking points needed "
        "to explain and defend the phase. Read a phase section from top to bottom and "
        "it stands on its own.",
    )

    # --------------------------------------------------------- version history
    heading(doc, "Version History", 1)
    table(
        doc,
        ["Version", "Date", "Phase", "Summary"],
        [
            ["0.1", "2026-12-02", "Phase 1", "Phase 1 design work consolidated and validated against the dataset."],
            ["0.2", "2026-12-02", "Phase 2", "Repository, Docker Compose infrastructure, MinIO and MongoDB verified."],
            ["0.3", "2026-12-02", "Phase 3", "Cleaned dataset, synthetic relational layer, validation, MinIO ingestion and Spark read check."],
        ],
        widths=[0.8, 1.1, 1.0, 3.1],
    )

    # ---------------------------------------------------------------- contents
    heading(doc, "Contents", 1)
    numbered(
        doc,
        [
            "Project overview",
            "Team roles and phase ownership",
            "Technology stack",
            "Decision log",
            "Phase 1 - Requirements, dataset analysis and architecture",
            "Phase 2 - Project setup and infrastructure foundation",
            "Phase 3 - Data preparation and ingestion",
            "Phase 4 to Phase 7 - Planned work",
            "Appendix A - Command reference",
            "Appendix B - Glossary",
            "Appendix C - Requirements traceability",
        ],
    )

    doc.add_page_break()

    # -------------------------------------------------------- project overview
    heading(doc, "1. Project Overview", 1)
    para(
        doc,
        "LastMile Optimizer is a data-driven delivery intelligence system. It combines "
        "geospatial analytics and machine learning to improve last-mile delivery success "
        "and operational efficiency. Last-mile delivery is the final stage of logistics, "
        "moving goods from a distribution centre to the customer. It is expensive and "
        "error-prone because unsuccessful attempts, inefficient driver movement and "
        "geographical variation in performance all add cost and delay.",
    )
    para(
        doc,
        "The system has three core capabilities:",
    )
    bullets(
        doc,
        [
            "Geospatial analysis of where deliveries happen and where problems concentrate.",
            "Machine-learning prediction of the probability that an upcoming delivery attempt will be unsuccessful, made before the driver departs.",
            "Route and operational analysis, reconstructing driver movements where GPS data is available.",
        ],
    )
    para(
        doc,
        "Two interfaces serve the users: a driver interface that shows assigned deliveries, "
        "risk estimates and preventive recommendations, and an operations dashboard that "
        "shows delivery performance, geographical hotspots and high-risk deliveries.",
    )

    heading(doc, "1.1 Objectives", 2)
    numbered(
        doc,
        [
            "Collect, integrate and process the lecturer-provided delivery dataset and any validated supplementary data.",
            "Perform geospatial analysis of delivery locations and operational activity.",
            "Reconstruct delivery routes and analyse driver movement where GPS data exists.",
            "Identify geographical patterns associated with unsuccessful attempts.",
            "Train a machine-learning model that predicts unsuccessful delivery attempts before departure.",
            "Generate preventive recommendations from predictions and historical evidence.",
            "Deliver driver and operations interfaces that expose the results.",
        ],
    )

    heading(doc, "1.2 Scope boundaries", 2)
    para(
        doc,
        "The prototype is deliberately bounded. It does not integrate with Amazon production "
        "systems, does not use real-time production GPS, does not perform automatic delivery "
        "cancellation, autonomous dispatch or fleet-wide vehicle-routing optimisation, and "
        "does not send customer notifications. It is a controlled demonstration of geospatial "
        "analytics and predictive modelling, not a commercial platform.",
    )

    # -------------------------------------------------------------- roles
    heading(doc, "2. Team Roles and Phase Ownership", 1)
    para(
        doc,
        "Work rotates between the two team members so that both gain experience across data "
        "engineering, machine learning, infrastructure and application development.",
    )
    table(
        doc,
        ["Phase", "Focus", "Lead"],
        [
            ["1", "Requirements, dataset analysis and architecture", "Both"],
            ["2", "Project setup and infrastructure foundation", "Person A"],
            ["3", "Data preparation and ingestion", "Person B"],
            ["4", "Geospatial processing with Spark and Sedona", "Person A"],
            ["5", "Feature engineering and machine learning", "Person B"],
            ["6", "Model serving and application integration", "Shared"],
            ["7", "Full integration, testing and presentation", "Both"],
        ],
        widths=[0.7, 4.4, 1.0],
    )

    # -------------------------------------------------------------- stack
    heading(doc, "3. Technology Stack", 1)
    table(
        doc,
        ["Component", "Technology", "Responsibility"],
        [
            ["Language", "Python 3.11", "Data processing, machine learning and backend"],
            ["Distributed processing", "Apache Spark", "Large-scale data processing"],
            ["Geospatial processing", "Apache Sedona", "Spatial joins, distance, density"],
            ["Machine learning", "Spark MLlib", "Gradient Boosted Trees classifier"],
            ["Object storage", "MinIO", "Raw, processed and model artifacts"],
            ["Application database", "MongoDB", "Deliveries, predictions and outcomes"],
            ["Backend", "FastAPI", "Prediction and analytics API"],
            ["Frontend", "React", "Driver interface and operations dashboard"],
            ["Containerisation", "Docker", "Service packaging"],
            ["Orchestration", "Docker Compose", "Local multi-service environment"],
        ],
        widths=[1.5, 1.5, 3.1],
    )
    para(
        doc,
        "The local workstation was confirmed to provide Python 3.11, Node.js 20, Java 21, "
        "Docker 28 and Docker Compose v2.34, so the stack can run without additional runtime "
        "installation.",
    )

    # --------------------------------------------------------- decision log
    heading(doc, "4. Decision Log", 1)
    para(
        doc,
        "Every significant technical or scope decision is recorded here with its rationale so "
        "the reasoning can be explained and defended later.",
    )
    table(
        doc,
        ["ID", "Decision", "Rationale", "Phase"],
        [
            ["DR-001", "Treat a delivery attempt as the prediction unit.",
             "A single order can need several attempts; each attempt has its own outcome. This matches the business-rule specification.", "1"],
            ["DR-002", "Predict a binary delivery_failure target (0 success, 1 failure).",
             "A binary classification target is clear, evaluable and directly supports risk categories.", "1"],
            ["DR-003", "Use Spark with Sedona for geospatial processing.",
             "Sedona provides spatial SQL functions and scales with Spark, matching the dataset and architecture requirements.", "1"],
            ["DR-004", "Use Spark MLlib Gradient Boosted Trees.",
             "GBT handles tabular data well, captures non-linear relationships and integrates with Spark.", "1"],
            ["DR-005", "Separate MinIO buckets into raw, processed and models.",
             "Keeps original data immutable and distinguishes derived data and artifacts, as required by the data-governance rules.", "2"],
            ["DR-006", "Use MongoDB for predictions, outcomes and history.",
             "Flexible document storage suits evolving prediction payloads and dashboard queries.", "1"],
            ["DR-007", "Compute historical features only from earlier records.",
             "Prevents data leakage and mirrors the real pre-departure prediction moment.", "1"],
            ["DR-008", "Use a chronological train/test split where timestamps allow.",
             "Evaluates the model on future-like records rather than randomly mixed data.", "1"],
            ["DR-009", "Build the real dataset plus a synthetic complementary layer.",
             "The original dataset has no delivery outcome, GPS traces, driver or route identifiers. Synthetic agents, routes, GPS traces and attempts are required to demonstrate the full capability; they are documented as experimental.", "1"],
            ["DR-010", "Initialise git locally without a remote.",
             "The team manages the remote repository separately; the local history captures progress.", "2"],
            ["DR-011", "Use Docker Compose profiles for Spark, backend and frontend.",
             "Only MinIO and MongoDB are needed in Phase 2; later services stay defined but inactive until their phase.", "2"],
            ["DR-012", "Use the elestio/minio image instead of minio/minio.",
             "The local registry proxy denied access to minio/minio and minio/mc; elestio/minio is a maintained MinIO image that also bundles the mc client.", "2"],
            ["DR-013", "Publish MongoDB on host port 27018.",
             "A MongoDB process already listens on 127.0.0.1:27017 on the workstation; using 27018 avoids a port collision while keeping the container port at 27017.", "2"],
            ["DR-014", "Keep all 43,739 original rows and flag problems instead of dropping them.",
             "Preserves traceability and lets later stages decide which records to use; modelling uses geo-valid rows while cleaning statistics remain auditable.", "3"],
            ["DR-015", "Define valid geography as latitude 6-37 and longitude 68-98.",
             "All genuine locations lie inside India; this flags the 3,693 rows with placeholder (0,0) coordinates without discarding their other attributes.", "3"],
            ["DR-016", "Derive zones on a 0.1-degree grid.",
             "A simple, deterministic spatial unit that supports density analysis and zone-level historical features without external boundary data.", "3"],
            ["DR-017", "Build the synthetic layer from unique agent attribute combinations.",
             "The original data has no driver identifier; grouping by Agent_Age, Agent_Rating, Vehicle and Area yields 1,017 stable synthetic agents whose attributes match the real rows.", "3"],
            ["DR-018", "Generate outcomes with a documented logistic model plus latent zone difficulty.",
             "Combines several plausible pre-departure factors, one latent per-zone effect and Bernoulli noise, then calibrates the intercept to the observed target rate instead of reusing a fixed constant.", "3"],
            ["DR-019", "Give 35% of failed primary attempts a second attempt.",
             "Mirrors real reattempt behaviour and yields a 12% reattempt share, giving the route and attempt tables a realistic sequence without inventing a third attempt.", "3"],
            ["DR-020", "Generate 6-30 GPS points per geo-valid attempt with monotonic timestamps.",
             "Produces trajectories that start near the store, end near the drop point and respect a capped speed, giving Spark and Sedona meaningful movement data.", "3"],
            ["DR-021", "Write Parquet with microsecond timestamps.",
             "Pandas writes nanosecond timestamps by default, which Spark 3.5 rejects with 'Illegal Parquet type: INT64 (TIMESTAMP(NANOS,false))'; coercing to microseconds fixes the mismatch.", "3"],
            ["DR-022", "Store both raw CSV and processed Parquet in MinIO.",
             "CSV keeps the data human-readable and portable; Parquet gives Spark columnar, typed reads. Manifests and the data dictionary sit beside them for governance.", "3"],
        ],
        widths=[0.55, 1.8, 3.15, 0.5],
    )

    # ================================================================ PHASE 1
    doc.add_page_break()
    heading(doc, "5. Phase 1 - Requirements, Dataset Analysis and Architecture", 1)
    kv_para(doc, "Lead", "Both team members")
    kv_para(doc, "Status", "Complete")
    kv_para(doc, "Primary artifact", "LASTMILE OPTIMIZER.docx (Phase 1 specification, version 1.0)")

    heading(doc, "5.1 Phase objective", 2)
    para(
        doc,
        "Understand what is being built before setting up the project: agree the prediction "
        "target, the data structures, the required features, the offline and online pipelines, "
        "and how the technologies communicate. The deliverable is a dataset analysis, agreed "
        "data schemas and an architecture diagram.",
    )

    heading(doc, "5.2 What the phase required", 2)
    table(
        doc,
        ["Deliverable (DOCX section 13)", "Required content"],
        [
            ["Project specification", "Problem, objectives, scope and users"],
            ["Dataset inventory", "Original files, schemas and dimensions"],
            ["Data-quality report", "Missing values, duplicates and inconsistencies"],
            ["Data dictionary", "Field definitions and data types"],
            ["Data requirements specification", "Available, derivable and missing data"],
            ["Conceptual data model", "Entities and relationships"],
            ["Synthetic data specification", "Additional schemas and generation rules"],
            ["Business rules", "Delivery workflow and prediction logic"],
            ["ML specification", "Target, features, training and evaluation"],
            ["System requirements", "Functional and non-functional requirements"],
            ["Architecture design", "Components, technologies and data flow"],
            ["Technical design specification", "Consolidated project blueprint"],
        ],
        widths=[2.6, 3.4],
    )

    heading(doc, "5.3 Inputs available at the start", 2)
    bullets(
        doc,
        [
            "amazon_delivery.csv - the lecturer-provided dataset (43,739 rows, 16 columns).",
            "phases of work.txt - the seven-phase task allocation.",
            "proposed architecture.png - the draft architecture image.",
        ],
    )

    heading(doc, "5.4 What was done", 2)
    numbered(
        doc,
        [
            "Defined the problem, vision, general objective and specific objectives.",
            "Scoped three core areas: geospatial analysis, delivery-failure prediction and route/operational analysis.",
            "Identified the target users (drivers and operations managers) and their needs.",
            "Specified in-scope and out-of-scope functionality.",
            "Inspected the dataset and recorded its dimensions, columns, data types and an initial data-quality assessment.",
            "Produced the data requirements catalogue, classifying each field as available, derivable or missing.",
            "Designed the conceptual data model of seven entities: Order, DeliveryAttempt, Driver, Location, Route, GPSTrace and the relationships between them.",
            "Defined synthetic-data rules for drivers, routes and GPS traces, including consistency constraints and target-generation precautions.",
            "Defined the business rules: the delivery attempt is the prediction unit; the target is delivery_failure (0/1); cancelled deliveries are not counted as failures.",
            "Specified candidate feature groups and the leakage rules (no post-departure or outcome information may be used).",
            "Selected Gradient Boosted Trees in Spark MLlib, defined risk bands (Low below 30%, Medium 30-60%, High 60% and above) and the evaluation metrics (precision, recall, F1, PR-AUC, confusion matrix).",
            "Wrote 21 functional requirements and the non-functional requirements for performance, reliability, scalability, maintainability, usability and reproducibility.",
            "Designed the seven-layer architecture and data flow, captured as a Mermaid diagram in the specification.",
        ],
    )

    heading(doc, "5.5 Dataset findings", 2)
    para(
        doc,
        "The dataset was profiled in detail during Phase 1 and re-validated at the start of "
        "Phase 2. These are the numbers the model and pipeline design rest on.",
    )
    table(
        doc,
        ["Property", "Finding"],
        [
            ["Rows and columns", "43,739 rows, 16 columns"],
            ["Identifier", "Order_ID is unique; no duplicate rows"],
            ["Date range", "2022-02-11 to 2022-04-06 (44 distinct dates)"],
            ["Outcome field", "None. There is no delivery status or failure label"],
            ["GPS / driver / route", "No GPS traces, driver ID or route ID"],
            ["Categorical fields", "Weather, Traffic, Vehicle, Area, Category"],
            ["Numeric fields", "Agent_Age, Agent_Rating, Store/Drop latitude and longitude, Delivery_Time"],
            ["Data-quality issues", "Trailing spaces in Traffic/Vehicle/Area; literal 'NaN' in Traffic; 91 Weather nulls; 3,505 store coordinates at (0,0); 53 Agent_Rating values above 5; 38 Agent_Age values below 18"],
            ["Signal in Delivery_Time", "Strongly related to Traffic (Jam about 148 min vs Low about 101 min), Weather (Cloudy/Fog about 137 min vs Sunny about 104 min) and Area (Semi-Urban about 239 min). Distance is essentially uncorrelated with Delivery_Time."],
        ],
        widths=[1.8, 4.2],
    )
    para(
        doc,
        "The central conclusion is that the original dataset cannot supply the delivery_failure "
        "target or the GPS traces that the specification calls for. This is the gap that the "
        "Phase 3 synthetic complementary layer fills.",
    )

    heading(doc, "5.6 Decisions made in Phase 1", 2)
    para(
        doc,
        "The full list is in the Decision Log (section 4). The decisions that originate in "
        "Phase 1 are DR-001 through DR-009.",
    )
    bullets(
        doc,
        [
            "The prediction unit is a delivery attempt, not an order.",
            "The target is a binary delivery_failure label.",
            "The stack is Spark + Sedona + Spark MLlib + MinIO + MongoDB + FastAPI + React.",
            "Synthetic data is permitted only where the original data is missing, and must be clearly distinguishable and documented.",
            "Synthetic outcomes must use several plausible factors and controlled randomness, never a single rate that is later reused as a feature.",
            "Historical features are computed only from records before the prediction moment.",
            "Evaluation uses a chronological split and reports precision, recall, F1, PR-AUC and a confusion matrix.",
        ],
    )

    heading(doc, "5.7 Problems found and how they were handled", 2)
    table(
        doc,
        ["Problem", "Handling"],
        [
            ["No delivery outcome in the dataset", "Recorded as a data gap; resolved in Phase 3 by generating a documented synthetic attempts layer."],
            ["No GPS traces, driver or route identifiers", "Recorded as a data gap; synthetic routes and GPS traces will be generated in Phase 3."],
            ["Dirty categorical values and nulls", "Queued for the Phase 3 cleaning step (trim whitespace, map literal 'NaN', handle nulls)."],
            ["Invalid store coordinates at (0,0)", "Queued for cleaning; these rows will be excluded or flagged for distance-based features."],
            ["Out-of-range Agent_Rating and Agent_Age", "Queued for validation and correction or exclusion."],
        ],
        widths=[2.3, 3.7],
    )

    heading(doc, "5.8 Deliverables produced", 2)
    table(
        doc,
        ["Deliverable", "Location"],
        [
            ["Phase 1 specification", "data and resources/LASTMILE OPTIMIZER.docx"],
            ["Phase allocation", "data and resources/phases of work.txt"],
            ["Architecture draft", "data and resources/proposed architecture.png"],
            ["Architecture summary", "docs/architecture/overview.md"],
            ["This journal, Phase 1 entry", "docs/PROJECT_JOURNAL.docx"],
        ],
        widths=[2.6, 3.4],
    )

    heading(doc, "5.9 How to defend this phase", 2)
    table(
        doc,
        ["Likely question", "Answer"],
        [
            ["Why predict delivery failure?", "Failure is the costly event in last-mile delivery: it causes repeat trips, delay and cost. Predicting it before departure lets the operator act."],
            ["Why a binary target?", "It is operationally meaningful, directly maps to risk categories and supports standard, well-understood evaluation metrics."],
            ["Why these technologies?", "Spark and Sedona handle the geospatial scale, MLlib provides GBT in the same environment, MinIO separates raw and processed data, MongoDB fits prediction documents and FastAPI/React keep the application modular."],
            ["Is synthetic data acceptable?", "Yes, because the original dataset genuinely lacks outcomes and GPS. The specification constrains synthetic data to be clearly labelled, internally consistent and documented as an experimental demonstration."],
            ["How do you prevent data leakage?", "Only pre-departure information is used, historical features are built from earlier records only, and Delivery_Time is excluded from the features."],
            ["Why does Delivery_Time not appear as a feature?", "It is only known after delivery; using it would leak the outcome into the prediction."],
        ],
        widths=[2.0, 4.0],
    )

    heading(doc, "5.10 Handover to Phase 2", 2)
    para(
        doc,
        "Phase 2 receives the agreed specification, the dataset location and the architecture. "
        "The work is to initialise the repository, create the folder structure, stand up MinIO "
        "and MongoDB with Docker Compose, and verify that the services start and communicate.",
    )

    # ================================================================ PHASE 2
    doc.add_page_break()
    heading(doc, "6. Phase 2 - Project Setup and Infrastructure Foundation", 1)
    kv_para(doc, "Lead", "Person A")
    kv_para(doc, "Status", "Complete")
    kv_para(doc, "Deliverable", "Initialised repository and a working MinIO + MongoDB Docker Compose environment")

    heading(doc, "6.1 Phase objective", 2)
    para(
        doc,
        "Initialise the project and prepare its working environment: create the repository, "
        "establish the folder structure, write the initial documentation, prepare the Docker "
        "Compose configuration, define the services and their network, configure MinIO and "
        "MongoDB, prepare environment templates, and prove the services start and communicate.",
    )

    heading(doc, "6.2 What the phase required", 2)
    table(
        doc,
        ["Requirement", "What it means"],
        [
            ["Repository", "Create the version-controlled project."],
            ["Folder structure", "Lay out infrastructure, data, spark, ml, backend, frontend and docs."],
            ["Documentation", "Initial README and architecture documentation."],
            ["Docker Compose", "Define the services, network and volumes."],
            ["MinIO and MongoDB", "Configure both services with persisted storage."],
            ["Environment templates", "Provide .env.example and configuration defaults."],
            ["Verification", "Test that the services start and communicate."],
        ],
        widths=[1.8, 4.2],
    )
    para(
        doc,
        "The phase explicitly does not require the full Spark/Sedona or model-serving environment yet; "
        "those are added in later phases.",
    )

    heading(doc, "6.3 Inputs available at the start", 2)
    bullets(
        doc,
        [
            "The Phase 1 specification and dataset in data and resources/.",
            "A workstation with Python 3.11, Node 20, Java 21, Docker 28 and Docker Compose v2.34.",
            "An empty project directory containing only the data folder.",
        ],
    )

    heading(doc, "6.4 What was done", 2)

    heading(doc, "6.4.1 Repository and structure", 3)
    para(
        doc,
        "A local git repository was initialised at the project root. The folder structure from the "
        "phase plan was created, with .gitkeep files so empty directories are tracked:",
    )
    table(
        doc,
        ["Path", "Purpose"],
        [
            ["infrastructure/", "Docker Compose and MinIO configuration"],
            ["data/samples/", "Sample and generated records"],
            ["data/schemas/", "Agreed data schemas"],
            ["spark/jobs/ and spark/utils/", "PySpark and Sedona processing"],
            ["ml/training/, ml/evaluation/, ml/models/", "Model training, evaluation and artifacts"],
            ["backend/app/", "FastAPI application"],
            ["frontend/", "React interfaces"],
            ["docs/architecture/", "Architecture notes"],
            ["docs/journal/", "Journal generator and Word document"],
            ["scripts/", "Setup and verification scripts"],
        ],
        widths=[2.5, 3.5],
    )

    heading(doc, "6.4.2 Docker Compose services", 3)
    para(
        doc,
        "infrastructure/docker-compose.yml defines the Phase 2 core services and three profiled "
        "stubs for later phases.",
    )
    table(
        doc,
        ["Service", "Image", "Purpose", "State in Phase 2"],
        [
            ["minio", "elestio/minio", "S3-compatible object storage on ports 9000/9001", "Active"],
            ["minio-init", "elestio/minio", "Creates raw, processed and models buckets once MinIO is healthy", "Runs once, then exits"],
            ["mongo", "mongo:7", "Application database on host port 27018", "Active"],
            ["spark-master / spark-worker", "apache/spark:3.5.1-python3", "Distributed processing", "Profiled, inactive"],
            ["backend", "python:3.11-slim", "FastAPI service", "Profiled, inactive"],
            ["frontend", "node:20-alpine", "React service", "Profiled, inactive"],
        ],
        widths=[1.3, 1.5, 2.4, 0.8],
    )
    para(
        doc,
        "All services share the bridge network lastmile-net and resolve each other by service "
        "name (minio, mongo, spark-master). Named volumes minio-data and mongo-data persist state. "
        "Healthchecks gate the bucket bootstrap so minio-init runs only after MinIO reports healthy.",
    )

    heading(doc, "6.4.3 Configuration and documentation", 3)
    bullets(
        doc,
        [
            ".env.example defines MinIO credentials and buckets, MongoDB credentials and URI, service ports and database name.",
            ".gitignore excludes .env, virtual environments, caches, node_modules, build output and generated artifacts.",
            "README.md documents the layout, quick start, service URLs and Docker Compose profiles.",
            "docs/architecture/overview.md summarises the seven layers, service topology and data flow.",
            "docs/journal/build_journal.py generates this Word journal reproducibly.",
        ],
    )

    heading(doc, "6.4.4 Verification approach", 3)
    para(
        doc,
        "scripts/verify_infra.py performs an active round-trip test rather than only checking that "
        "containers exist. For MinIO it lists buckets, confirms raw, processed and models exist, "
        "then writes, reads and deletes a probe object. For MongoDB it authenticates, pings the "
        "server, inserts, reads and deletes a probe document. It prints PASS or FAIL for each "
        "service and returns a non-zero exit code on failure.",
    )

    heading(doc, "6.5 Problems encountered and solutions", 2)
    table(
        doc,
        ["Problem", "Cause", "Solution"],
        [
            ["Docker engine unreachable", "Docker Desktop was not running (named pipe missing).", "Started Docker Desktop and polled docker info until the engine was ready (about 10 seconds)."],
            ["minio/minio and minio/mc images denied", "The registry proxy returned 'pull access denied' for the MinIO repositories.", "Switched to elestio/minio, a maintained MinIO image that also bundles the mc client, and used it for both the server and the bucket bootstrap."],
            ["MongoDB authentication failed from the host", "A native mongod already listened on 127.0.0.1:27017, so localhost reached the wrong server.", "Published the container on host port 27018 and updated the URI; container port remains 27017."],
            ["Compose did not read the root .env", "Compose loads .env from the compose file directory by default.", "Pass --env-file .env in the documented commands and kept matching defaults in the compose file."],
            ["MinIO healthcheck used mc alias", "The image healthcheck needed a configured alias.", "Used the HTTP health endpoint via curl, which ships with the image."],
        ],
        widths=[1.5, 2.3, 2.2],
    )

    heading(doc, "6.6 Deliverables produced", 2)
    table(
        doc,
        ["Deliverable", "Location"],
        [
            ["Git repository", ".git/"],
            ["Folder structure", "infrastructure/, data/, spark/, ml/, backend/, frontend/, docs/, scripts/"],
            ["Docker Compose", "infrastructure/docker-compose.yml"],
            ["Environment template", ".env.example"],
            ["Ignore rules", ".gitignore"],
            ["README", "README.md"],
            ["Architecture summary", "docs/architecture/overview.md"],
            ["Infrastructure verifier", "scripts/verify_infra.py"],
            ["Project journal", "docs/PROJECT_JOURNAL.docx"],
        ],
        widths=[2.4, 3.6],
    )

    heading(doc, "6.7 Reproduction and verification", 2)
    para(doc, "Reproduce from a clean checkout:", bold=True)
    numbered(
        doc,
        [
            "Copy .env.example to .env and adjust credentials if required.",
            "Start the services: docker compose --env-file .env -f infrastructure/docker-compose.yml up -d",
            "Wait for the containers to report healthy: docker compose --env-file .env -f infrastructure/docker-compose.yml ps",
            "Run the verifier: python scripts/verify_infra.py",
        ],
    )
    para(doc, "Expected result:", bold=True)
    table(
        doc,
        ["Service", "Expected status", "Expected verifier output"],
        [
            ["minio", "Up (healthy), ports 9000-9001 mapped", "[minio] buckets found: ['models', 'processed', 'raw'] and PASS read/write probe object"],
            ["mongo", "Up (healthy), host port 27018 mapped", "[mongo] PASS connected, databases usable"],
        ],
        widths=[1.3, 2.3, 2.4],
    )

    heading(doc, "6.8 Evidence of completion", 2)
    para(
        doc,
        "The environment was actually started and tested on 2026-12-02. The captured results were:",
    )
    table(
        doc,
        ["Check", "Observed result"],
        [
            ["Container status", "lastmile-minio Up (healthy); lastmile-mongo Up (healthy)"],
            ["MinIO buckets", "models, processed, raw"],
            ["MinIO round-trip", "Probe object written, read back identical and deleted - PASS"],
            ["MongoDB round-trip", "Authenticated, pinged, probe document inserted, found and deleted - PASS"],
            ["Verifier summary", "minio PASS; mongo PASS"],
        ],
        widths=[1.8, 4.2],
    )

    heading(doc, "6.9 How to defend this phase", 2)
    table(
        doc,
        ["Likely question", "Answer"],
        [
            ["Why MinIO and MongoDB rather than one store?", "MinIO is object storage for large raw and processed files and model artifacts; MongoDB stores small, evolving application documents such as predictions and outcomes. The split follows the architecture."],
            ["Why bucket separation?", "It keeps the original data immutable and clearly separates raw, processed and model data, which supports reproducibility and governance."],
            ["Why Docker Compose profiles?", "Phase 2 only needs storage. Profiles keep later services declared but inactive, so the environment stays small and each phase adds only what it needs."],
            ["How do you know it actually works?", "The verifier performs real write/read/delete round-trips against both services, not just a port check, and returns a failure exit code if anything is wrong."],
            ["Why port 27018 for MongoDB?", "A local MongoDB already occupied 127.0.0.1:27017 on the workstation; 27018 avoids the conflict without changing the container's internal port."],
            ["Why elestio/minio?", "The registry proxy rejected the official minio/minio and minio/mc images; elestio/minio is a maintained MinIO image with the mc client included, so behaviour is unchanged."],
            ["How is this reproducible?", "All configuration is in compose and .env.example, and the verification is a scripted command with a clear pass/fail result."],
        ],
        widths=[2.0, 4.0],
    )

    heading(doc, "6.10 Handover to Phase 3", 2)
    para(
        doc,
        "Phase 3 receives a running object store with raw, processed and models buckets and a "
        "connected MongoDB. Person B can now clean the original dataset, generate the synthetic "
        "relational layer (agents, routes, GPS traces and delivery attempts with outcomes), and "
        "upload raw and derived data into MinIO. Person A supports the ingestion and confirms "
        "that Spark can later read the stored data.",
    )

    # ================================================================ PHASE 3
    doc.add_page_break()
    heading(doc, "7. Phase 3 - Data Preparation and Ingestion", 1)
    kv_para(doc, "Lead", "Person B")
    kv_para(doc, "Status", "Complete")
    kv_para(doc, "Deliverable", "Cleaned original dataset, synthetic relational layer, validated Parquet and MinIO ingestion")

    heading(doc, "7.1 Phase objective", 2)
    para(
        doc,
        "Turn the raw lecturer-provided CSV into analysis-ready data. The phase cleans the "
        "original records, supplies the entities the original file lacks (agents, routes, "
        "delivery attempts with outcomes and GPS traces) in a documented synthetic layer, "
        "validates the result, and stores raw and processed data in MinIO so later Spark "
        "jobs and the machine-learning phase can consume it.",
    )

    heading(doc, "7.2 What the phase required", 2)
    table(
        doc,
        ["Requirement", "What it means"],
        [
            ["Cleaning", "Trim and normalise categorical fields, map literal 'NaN', handle missing values, correct out-of-range age and rating, and deal with placeholder coordinates."],
            ["Derivation", "Create distance, time-of-day, weekend and zone fields needed for modelling and spatial analysis."],
            ["Synthetic relational layer", "Generate agents, routes, delivery attempts with outcomes and GPS traces that stay consistent with the original rows."],
            ["Validation", "Prove row counts, keys, relationships, ranges, geography and timestamp ordering."],
            ["Ingestion", "Place the original file, synthetic tables, processed Parquet, manifests and the data dictionary in MinIO."],
            ["Readiness", "Confirm that Spark can actually read the stored data before Phase 4 begins."],
        ],
        widths=[1.8, 4.2],
    )

    heading(doc, "7.3 Inputs available at the start", 2)
    bullets(
        doc,
        [
            "amazon_delivery.csv - 43,739 rows, 16 columns, no outcome or GPS fields.",
            "The Phase 1 specification: entity model, synthetic-data rules and leakage constraints.",
            "The Phase 2 environment: MinIO with raw, processed and models buckets, and a connected MongoDB.",
        ],
    )

    heading(doc, "7.4 What was done", 2)

    heading(doc, "7.4.1 Cleaning the original dataset", 3)
    para(
        doc,
        "scripts/clean_data.py reads the original CSV, applies every rule recorded in Phase 1, "
        "and writes a 30-column cleaned table to CSV and Parquet. No rows are dropped: problems "
        "are corrected or flagged so the cleaning is auditable.",
    )
    table(
        doc,
        ["Rule", "Action", "Observed count"],
        [
            ["Categorical whitespace", "Trim Weather, Traffic, Vehicle, Area and Category", "Applied to all rows"],
            ["Literal 'NaN ' in Traffic", "Map to Unknown", "91 rows"],
            ["Missing Weather", "Fill with Unknown", "91 rows"],
            ["Area typo", "Map Metropolitian to Metropolitan", "Corrected before grouping"],
            ["Agent_Age below 18", "Clip to 18", "38 rows"],
            ["Agent_Rating above 5", "Clip to 5", "53 rows"],
            ["Agent_Rating missing", "Impute the median (4.7)", "54 rows"],
            ["Placeholder store coordinates", "Flag store_coord_valid = 0 when outside latitude 6-37 / longitude 68-98", "3,693 rows"],
            ["Placeholder drop coordinates", "Flag drop_coord_valid = 0 under the same bounding box", "3,505 rows"],
            ["Distance", "Haversine distance when both coordinate pairs are valid, otherwise null", "40,046 values; mean 9.72 km, median 9.19 km, max 20.97 km"],
            ["Pickup rollover", "Add one day when pickup time is earlier than order time", "Applied where needed"],
            ["Time features", "Derive order_hour, day_of_week and is_weekend", "All rows"],
            ["Zone", "Assign zone_id on a 0.1-degree grid", "145 distinct zones"],
        ],
        widths=[1.5, 2.5, 2.0],
    )

    heading(doc, "7.4.2 The synthetic relational layer", 3)
    para(
        doc,
        "scripts/generate_synthetic.py builds four tables on top of the cleaned records with a "
        "fixed seed (42). Every generated row carries is_synthetic = 1, and the original data is "
        "never modified.",
    )
    table(
        doc,
        ["Table", "Rows", "How it is built"],
        [
            ["agents", "1,017", "One agent per unique (age, rating, vehicle) combination in the source; experience_years is derived."],
            ["routes", "17,545", "One route per agent per delivery day, grouping that agent's attempts; planned distance from store-drop haversine and actual distance from the generated GPS."],
            ["delivery_attempts", "46,383", "One primary attempt per order (43,739) plus a second attempt for 35% of failures (2,644 reattempts)."],
            ["gps_traces", "1,030,497", "Six to thirty timestamped points for each of the 42,583 geo-valid attempts, starting near the store, ending near the drop point and respecting a capped speed."],
        ],
        widths=[1.3, 0.9, 3.8],
    )
    para(
        doc,
        "Outcomes are not drawn from a single fixed rate. A logistic score combines traffic, "
        "weather, area, agent rating, agent age, vehicle, distance, hour, category and attempt "
        "number, plus a latent per-zone difficulty and Bernoulli noise. The intercept is "
        "calibrated so the primary failure rate matches the realistic target of 17%; the "
        "generator reports 17.03%. Reattempts are calibrated separately and land at 12.1%. "
        "Delivery_Time and any post-departure information are excluded by design, so the label "
        "cannot leak into the features.",
    )

    heading(doc, "7.4.3 Validation", 3)
    para(
        doc,
        "scripts/validate_data.py runs 41 checks and writes data/generated/validation_report.json. "
        "The checks cover schema and column presence, key uniqueness, referential integrity "
        "(every attempt points to a real order, agent and route), row counts, date ranges, "
        "coordinate bounds, binary outcomes, the primary failure rate, the reattempt share, "
        "GPS timestamp monotonicity, the speed cap, distance range, zone count and null "
        "constraints. All 41 checks passed.",
    )

    heading(doc, "7.4.4 Ingestion into MinIO", 3)
    para(
        doc,
        "scripts/upload_to_minio.py uploads the original file, the synthetic CSVs, the processed "
        "Parquet, the manifests and the data dictionary, then prints a remote inventory to prove "
        "what is stored. The upload overwrites objects by key, so re-running the pipeline is "
        "idempotent.",
    )
    table(
        doc,
        ["Bucket / prefix", "Contents"],
        [
            ["raw/original/", "amazon_delivery.csv (unmodified)"],
            ["raw/synthetic/", "agents.csv, routes.csv, delivery_attempts.csv, gps_traces.csv"],
            ["raw/schemas/", "DATA_DICTIONARY.md"],
            ["raw/manifests/", "manifest.json, cleaning_report.json, validation_report.json"],
            ["processed/", "agents, deliveries_clean, delivery_attempts, gps_traces and routes as Parquet"],
        ],
        widths=[1.8, 4.2],
    )

    heading(doc, "7.5 Key numbers", 2)
    table(
        doc,
        ["Measure", "Result"],
        [
            ["Original to cleaned", "43,739 rows x 16 columns to 43,739 rows x 30 columns"],
            ["Geo-valid rows", "40,046 (91.6% of orders)"],
            ["Invalid store / drop coordinates", "3,693 / 3,505 (flagged, not dropped)"],
            ["Distance", "40,046 values; mean 9.72 km, median 9.19 km, maximum 20.97 km"],
            ["Distinct zones", "145 on a 0.1-degree grid"],
            ["Synthetic agents", "1,017"],
            ["Synthetic routes", "17,545, spanning 2022-02-11 to 2022-04-08"],
            ["Delivery attempts", "46,383 = 43,739 primary + 2,644 reattempts"],
            ["Primary failure rate", "17.03% (target 17%)"],
            ["Reattempt failure rate", "12.1% (target 12%)"],
            ["GPS points", "1,030,497 across 42,583 attempts (about 24 points per attempt)"],
            ["Validation", "41 of 41 checks passed"],
            ["MinIO content", "14 objects, 150.22 MB (decimal; about 143 MiB)"],
        ],
        widths=[2.1, 3.9],
    )

    heading(doc, "7.6 Decisions made in Phase 3", 2)
    para(
        doc,
        "The full reasoning is in the Decision Log (DR-014 to DR-022). The main choices were: "
        "keep every row and flag problems rather than delete records; use a latitude/longitude "
        "bounding box to detect placeholder coordinates; use a 0.1-degree grid for zones; build "
        "agents from observed attribute combinations; generate outcomes from multiple pre-departure "
        "factors with a latent zone effect and calibrate the rate; give 35% of failures a second "
        "attempt; generate 6-30 GPS points per geo-valid attempt; write Parquet with microsecond "
        "timestamps; and store both CSV and Parquet in MinIO.",
    )

    heading(doc, "7.7 Problems encountered and solutions", 2)
    table(
        doc,
        ["Problem", "Cause", "Solution"],
        [
            ["Traffic contained the literal text 'NaN '", "Dirty export value, not a true null.", "Trimmed the field and mapped the literal to Unknown, together with genuinely missing weather."],
            ["Store and drop coordinates at (0,0)", "Placeholder values for unknown locations.", "Flagged with a validity bounding box; distance is computed only when both pairs are valid."],
            ["Impossible agent ages and ratings", "Data-entry noise.", "Clipped age to 18-65 and rating to 1-5, and imputed 54 missing ratings with the median."],
            ["Spark rejected the Parquet files", "Pandas wrote nanosecond timestamps; Spark 3.5 raised 'Illegal Parquet type: INT64 (TIMESTAMP(NANOS,false))'.", "Wrote Parquet with coerce_timestamps='us' and allow_truncated_timestamps=True; all tables then read correctly."],
            ["Spark could not start for an S3A read on Windows", "Hadoop looked for winutils and reported 'HADOOP_HOME and hadoop.home.dir are unset'.", "Installed Hadoop 3.3.1 winutils into a git-ignored .hadoop folder and set HADOOP_HOME and PATH; the Linux Spark containers in Phase 4 do not need this step."],
            ["First MinIO read reported PATH_NOT_FOUND", "The first path assumed a directory; MinIO stores the file as a single object key.", "Read the exact key s3a://processed/<table>.parquet."],
            ["ShutdownHookManager temp-dir error after a Spark run", "Windows file locking during Spark shutdown.", "Benign cleanup message; it appears after a successful read and does not affect results."],
        ],
        widths=[1.6, 2.3, 2.1],
    )

    heading(doc, "7.8 Deliverables produced", 2)
    table(
        doc,
        ["Deliverable", "Location"],
        [
            ["Cleaning pipeline", "scripts/clean_data.py"],
            ["Synthetic generator", "scripts/generate_synthetic.py"],
            ["Validation suite", "scripts/validate_data.py"],
            ["MinIO uploader", "scripts/upload_to_minio.py"],
            ["One-command pipeline", "scripts/run_phase3.py"],
            ["Spark read check", "scripts/spark_read_check.py"],
            ["Optional Windows helper", "scripts/setup_winutils.ps1"],
            ["Data dictionary and lineage", "data/schemas/DATA_DICTIONARY.md"],
            ["Committed samples", "data/samples/sample_*.csv"],
            ["Generated datasets and reports", "data/generated/ (git-ignored)"],
            ["Stored data", "MinIO raw/ and processed/"],
            ["This journal, Phase 3 entry", "docs/PROJECT_JOURNAL.docx"],
        ],
        widths=[2.4, 3.6],
    )

    heading(doc, "7.9 Reproduction and verification", 2)
    para(doc, "Run the whole phase with one command:", bold=True)
    para(doc, "python scripts/run_phase3.py")
    para(doc, "Or run the steps individually:", bold=True)
    numbered(
        doc,
        [
            "python scripts/clean_data.py",
            "python scripts/generate_synthetic.py",
            "python scripts/validate_data.py",
            "python scripts/upload_to_minio.py",
            "python scripts/spark_read_check.py",
            "python scripts/spark_read_check.py --minio",
        ],
    )
    para(doc, "Expected result:", bold=True)
    table(
        doc,
        ["Step", "Expected output"],
        [
            ["Clean", "43,739 rows preserved; geo-valid rows 40,046; 145 zones; distance statistics printed."],
            ["Generate", "agents 1,017; routes 17,545; attempts 46,383; GPS 1,030,497; primary failure rate 0.1703."],
            ["Validate", "Validation: 41/41 checks passed."],
            ["Upload", "14 objects uploaded and a remote inventory listing."],
            ["Spark local", "All five tables read with the expected row counts."],
            ["Spark MinIO", "The same five tables read from s3a://processed and 'PASSED against MinIO'."],
        ],
        widths=[1.5, 4.5],
    )

    heading(doc, "7.10 Evidence of completion", 2)
    table(
        doc,
        ["Check", "Observed result"],
        [
            ["Cleaning", "43,739 in and 43,739 out; 40,046 geo-valid; 145 zones; mean distance 9.72 km."],
            ["Generation", "1,017 agents, 17,545 routes, 46,383 attempts, 1,030,497 GPS points; primary failure 0.1703, reattempt failure 0.121."],
            ["Validation", "41 of 41 checks passed; validation_report.json written."],
            ["Spark local read", "deliveries_clean 43,739; delivery_attempts 46,383; agents 1,017; routes 17,545; gps_traces 1,030,497."],
            ["Spark MinIO read", "The same counts read from s3a://processed/<table>.parquet; PASSED against MinIO."],
            ["MinIO inventory", "14 objects, 150.22 MB; raw, processed, schemas and manifests present."],
            ["Signal check", "A quick HistGradientBoosting baseline on pre-departure factors, without zone history, reached ROC-AUC 0.636 and PR-AUC 0.256 against a 17% positive rate, showing the label is learnable but not trivially separable."],
        ],
        widths=[1.8, 4.2],
    )

    heading(doc, "7.11 How to defend this phase", 2)
    table(
        doc,
        ["Likely question", "Answer"],
        [
            ["Why generate outcomes at all?", "The original dataset has no delivery status, GPS, driver or route fields, so the specification's prediction and route-analysis capabilities cannot be demonstrated without supplementary data. The layer is seeded, labelled is_synthetic, documented and excluded from any claim about real-world performance."],
            ["Is the target rigged to be easy?", "No. It comes from a multi-factor logistic model with a latent per-zone difficulty and Bernoulli noise, calibrated only at the intercept. A quick baseline without zone history reaches AUC 0.64, so the signal is moderate and realistic rather than perfect."],
            ["Why keep invalid rows?", "Dropping them would hide data-quality problems and break traceability. They are flagged, and modelling uses only geo-valid attempts, so the audit trail and the modelling set are both defensible."],
            ["How is leakage prevented?", "Delivery_Time and post-departure information are excluded, and outcomes are generated only from information available before departure. Zone difficulty is latent, so downstream models can only learn it from past outcomes."],
            ["Why 35% reattempts?", "It mirrors the real behaviour that some failures are retried, produces a 12% reattempt share, and keeps the scope to one reattempt rather than an open-ended chain."],
            ["Why both CSV and Parquet?", "CSV is portable and human-auditable; Parquet is typed and columnar for Spark. Keeping both supports governance and performance."],
            ["How do you know Spark can use it?", "Spark read all five processed tables locally and directly from MinIO with matching row counts. The nanosecond-timestamp incompatibility was found and fixed rather than assumed away."],
            ["Is the pipeline reproducible?", "A fixed seed (42), scripted steps and a manifest recording the source, parameters, row counts and geospatial summary make the run repeatable; the one-command pipeline reruns every stage."],
        ],
        widths=[2.0, 4.0],
    )

    heading(doc, "7.12 Handover to Phase 4", 2)
    para(
        doc,
        "Phase 4 receives clean, validated Parquet in MinIO plus GPS traces with monotonic "
        "timestamps, route identifiers and zone assignments. Person A can now use PySpark and "
        "Sedona to build spatial points, reconstruct trajectories, compute consecutive "
        "distances, measure zone density and write geospatial features back to MinIO. The "
        "local and S3A read checks prove the storage path is ready.",
    )

    # ============================================================ PHASES 4-7
    doc.add_page_break()
    heading(doc, "8. Phase 4 to Phase 7 - Planned Work", 1)
    para(
        doc,
        "The remaining phases are summarised here and will be expanded into full journal entries "
        "as they are completed.",
    )
    table(
        doc,
        ["Phase", "Lead", "Planned work", "Deliverable"],
        [
            ["4 - Geospatial processing", "Person A",
             "Load GPS with PySpark, order by timestamp, build Sedona points, reconstruct trajectories, compute consecutive distances and zone density, write Parquet to MinIO.",
             "Reconstructed routes, distances and geographical features"],
            ["5 - Feature engineering and ML", "Person B",
             "Build historical and temporal features without leakage, train GBT in Spark MLlib, evaluate with precision/recall/F1/PR-AUC/confusion matrix, select a threshold and save the model.",
             "Trained model, evaluation report and threshold"],
            ["6 - Serving and application", "Shared",
             "FastAPI endpoints for deliveries, predictions, outcomes and analytics; MongoDB history; React driver interface and manager dashboard.",
             "Working prediction API and interfaces"],
            ["7 - Integration and presentation", "Both",
             "Run the full stack through Docker Compose, test every capability end to end, fix integration issues and prepare the demonstration.",
             "End-to-end prototype and defensible presentation"],
        ],
        widths=[1.4, 0.8, 2.6, 1.2],
    )

    # ------------------------------------------------------------- appendix A
    doc.add_page_break()
    heading(doc, "Appendix A - Command Reference", 1)
    table(
        doc,
        ["Task", "Command"],
        [
            ["Create environment file", "Copy-Item .env.example .env"],
            ["Start core services", "docker compose --env-file .env -f infrastructure/docker-compose.yml up -d"],
            ["Show service status", "docker compose --env-file .env -f infrastructure/docker-compose.yml ps"],
            ["Verify infrastructure", "python scripts/verify_infra.py"],
            ["View logs", "docker compose --env-file .env -f infrastructure/docker-compose.yml logs -f"],
            ["Stop services", "docker compose --env-file .env -f infrastructure/docker-compose.yml down"],
            ["Start Spark services", "docker compose --env-file .env -f infrastructure/docker-compose.yml --profile processing up -d"],
            ["Run the Phase 3 pipeline", "python scripts/run_phase3.py"],
            ["Clean the dataset", "python scripts/clean_data.py"],
            ["Generate the synthetic layer", "python scripts/generate_synthetic.py"],
            ["Validate the datasets", "python scripts/validate_data.py"],
            ["Upload to MinIO", "python scripts/upload_to_minio.py"],
            ["Spark read (local)", "python scripts/spark_read_check.py"],
            ["Spark read (MinIO)", "python scripts/spark_read_check.py --minio"],
            ["Prepare Windows winutils", "./scripts/setup_winutils.ps1"],
            ["Regenerate journal", "python docs/journal/build_journal.py"],
        ],
        widths=[2.0, 4.0],
    )

    # ------------------------------------------------------------- appendix B
    heading(doc, "Appendix B - Glossary", 1)
    table(
        doc,
        ["Term", "Meaning"],
        [
            ["Last mile", "The final delivery leg from a distribution centre to the customer."],
            ["Delivery attempt", "One attempt to deliver an order; an order may require several."],
            ["delivery_failure", "Binary target: 0 for a successful attempt, 1 for an unsuccessful attempt."],
            ["Data leakage", "Using information that would not be available at prediction time, producing unrealistic results."],
            ["Sedona", "Apache Sedona, a spatial extension for Spark."],
            ["GBT", "Gradient Boosted Trees, a tree-ensemble classifier."],
            ["PR-AUC", "Area under the precision-recall curve, useful for imbalanced classification."],
            ["Synthetic data", "Generated data that supplements the original dataset when a required field is missing."],
            ["MinIO", "S3-compatible object storage used for raw, processed and model data."],
            ["Parquet", "A typed, columnar file format used for the processed datasets."],
            ["S3A", "The Hadoop filesystem connector that lets Spark read S3-compatible storage such as MinIO."],
            ["Zone", "A 0.1-degree grid cell used as a spatial unit for density and historical features."],
            ["Reattempt", "A second delivery attempt after a primary attempt failed."],
            ["Manifest", "A JSON record of generation parameters, source paths and row counts."],
            ["winutils", "Windows helper binaries required by Hadoop and Spark file access on Windows."],
        ],
        widths=[1.5, 4.5],
    )

    # ------------------------------------------------------------- appendix C
    heading(doc, "Appendix C - Requirements Traceability", 1)
    para(
        doc,
        "Functional requirements from the Phase 1 specification and where they are addressed. "
        "Phases 4-7 complete the remaining rows.",
    )
    table(
        doc,
        ["Requirement", "Description", "Addressed in"],
        [
            ["FR-01", "Import delivery datasets", "Phase 3 (complete)"],
            ["FR-02", "Validate and preprocess records", "Phase 3 (complete)"],
            ["FR-03", "Integrate delivery, geographical and operational data", "Phase 3 (complete)"],
            ["FR-04", "Maintain entity relationships", "Phase 3 (complete)"],
            ["FR-05", "Visualise delivery locations", "Phase 6"],
            ["FR-06", "Calculate geographical distances", "Phase 4"],
            ["FR-07", "Analyse density and geographical performance", "Phase 4"],
            ["FR-08", "Identify recurring failure areas", "Phase 4 / 5"],
            ["FR-09", "Reconstruct historical routes", "Phase 4"],
            ["FR-10", "Prepare data for training", "Phase 5"],
            ["FR-11", "Train the failure classifier", "Phase 5"],
            ["FR-12", "Generate failure probabilities", "Phase 5 / 6"],
            ["FR-13", "Classify risk categories", "Phase 5 / 6"],
            ["FR-14", "Evaluate model performance", "Phase 5"],
            ["FR-15", "Generate recommendations", "Phase 6"],
            ["FR-16", "Drivers view assigned deliveries", "Phase 6"],
            ["FR-17", "Drivers view risk and recommendations", "Phase 6"],
            ["FR-18", "Drivers record outcomes", "Phase 6"],
            ["FR-19", "Managers view performance", "Phase 6"],
            ["FR-20", "Managers explore geographical patterns", "Phase 6"],
            ["FR-21", "Monitor route and driver information", "Phase 6"],
        ],
        widths=[0.8, 3.7, 1.5],
    )

    doc.save(OUTPUT)
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    build()
