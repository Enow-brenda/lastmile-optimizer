"""Build the LastMile Optimizer presentation.

Run from the repository root:
    python docs/presentation/build_presentation.py
"""

from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt

import deck_theme as D
from presenter_notes import NOTES

OUT = Path(__file__).resolve().parent / "LastMile_Optimizer_CloudComputing.pptx"


def new_slide(prs):
    return prs.slides.add_slide(prs.slide_layouts[6])


def set_notes(slide, number: int) -> None:
    slide.notes_slide.notes_text_frame.text = NOTES[number]


def slide_title(prs):
    s = new_slide(prs)
    D.add_picture_cover(s, D.ASSETS / "title_bg.jpg", 0, 0, D.SLIDE_W, D.SLIDE_H)

    D.add_text(
        s,
        "SAINT JEAN ING\u00c9NIEUR  \u00b7  CLOUD COMPUTING & VIRTUALISATION",
        0.82,
        0.72,
        9.8,
        0.3,
        size=9.5,
        color=D.TEAL,
        bold=True,
    )
    D.add_text(
        s,
        "LastMile\nOptimizer",
        0.82,
        1.22,
        8.2,
        1.7,
        size=54,
        color=D.WHITE,
        bold=True,
        line_spacing=0.86,
    )
    D.add_text(
        s,
        "Predicting last-mile delivery failure with a reproducible,\ncloud-native pipeline.",
        0.84,
        3.24,
        7.4,
        1.0,
        size=21,
        color="DDEAF3",
        line_spacing=1.04,
    )
    D.add_line(s, 0.86, 4.55, 7.5, 4.55, color=D.TEAL, width=1.6)
    D.add_text(
        s,
        "NANA IVANA   \u00b7   ENOW EWEH",
        0.86,
        4.75,
        7.2,
        0.36,
        size=14,
        color=D.WHITE,
        bold=True,
    )
    D.add_text(
        s,
        "Cloud Computing and Virtualisation  \u00b7  December 2026",
        0.86,
        5.13,
        7.2,
        0.3,
        size=10.5,
        color="A9C0D2",
    )
    D.add_text(
        s,
        "Live system walkthrough inside",
        0.86,
        5.65,
        5.2,
        0.3,
        size=10,
        color=D.AMBER,
        bold=True,
    )

    badge = D.add_box(s, 10.35, 6.18, 2.32, 0.55, fill=D.NAVY, line=D.TEAL, line_width=1.0, radius=0.5)
    tf = badge.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    para = tf.paragraphs[0]
    para.alignment = PP_ALIGN.CENTER
    run = para.add_run()
    run.text = "16 SLIDES  \u00b7  20 MIN"
    run.font.name = D.FONT
    run.font.size = Pt(9)
    run.font.bold = True
    run.font.color.rgb = D.C(D.WHITE)

    D.add_photo_credit(s, "Photo: Unsplash", x=10.85, y=7.16, dark=True)
    set_notes(s, 1)
    return s


def slide_problem(prs):
    s = new_slide(prs)
    D.set_bg(s, D.OFFWHITE)
    D.add_header(
        s,
        2,
        "01 \u00b7 THE PROBLEM",
        "The last mile is where promises break",
        subtitle="A failed attempt is a cost, a delay and a customer experience problem. It is also predictable enough to triage.",
    )

    D.add_text(
        s,
        "Failure is not rare enough to ignore.",
        0.65,
        2.05,
        6.9,
        0.42,
        size=20,
        color=D.INK,
        bold=True,
    )
    D.add_text(
        s,
        "We are not predicting traffic or solving every operational problem. We are asking a narrower question: given only what is known before departure, which attempts carry more risk?",
        0.65,
        2.58,
        6.9,
        1.15,
        size=13.2,
        color=D.BODY,
        line_spacing=1.12,
    )
    D.add_bullets(
        s,
        [
            "Customer availability and access problems",
            "Route plans that ignore zone-level friction",
            "Risk that is visible only after the attempt fails",
        ],
        0.65,
        3.90,
        6.9,
        1.35,
        size=13.2,
        accent=D.CORAL,
        spacing=8,
    )

    stats = [
        ("17.77%", "primary failure rate", D.SOFT_CORAL, D.CORAL),
        ("40", "hotspot zones", D.SOFT_AMBER, D.AMBER),
        ("145", "zones analysed", D.SOFT_TEAL, D.TEAL_DARK),
    ]
    for index, (value, label, fill, accent) in enumerate(stats):
        x = 0.65 + index * 2.35
        D.add_box(s, x, 5.45, 2.15, 1.05, fill=fill, line=None, radius=0.12)
        D.add_text(s, value, x + 0.17, 5.56, 1.8, 0.45, size=25, color=accent, bold=True)
        D.add_text(s, label, x + 0.17, 6.04, 1.85, 0.25, size=9.2, color=D.BODY)

    D.add_picture_cover(s, D.ASSETS / "problem_image.jpg", 8.02, 1.84, 4.66, 4.55)
    D.add_box(s, 8.02, 5.30, 4.66, 1.09, fill=D.NAVY, line=None, radius=0.0)
    D.add_text(
        s,
        "The useful question is not \u201cwho failed?\u201d\nIt is \u201cwhere should we look before departure?\u201d",
        8.22,
        5.46,
        4.25,
        0.78,
        size=11.5,
        color=D.WHITE,
        bold=True,
        line_spacing=1.08,
    )
    D.add_photo_credit(s, "Photo: Unsplash", x=8.05, y=6.52, dark=False)
    set_notes(s, 2)
    return s


def slide_objectives(prs):
    s = new_slide(prs)
    D.set_bg(s, D.OFFWHITE)
    D.add_header(
        s,
        3,
        "02 \u00b7 THE GAP",
        "From raw data to an early warning",
        subtitle="Three outcomes shaped the build: see risk earlier, act on the places that matter, and prove the result is repeatable.",
    )

    cards = [
        (
            "01",
            "See risk earlier",
            "Score an attempt before departure using only pre-departure facts: distance, zone demand, route plan and density.",
            D.TEAL,
            D.SOFT_TEAL,
        ),
        (
            "02",
            "Act on the map",
            "Turn noisy GPS and delivery attempts into spatial evidence: zones, trajectories and 40 failure hotspots.",
            D.AMBER,
            D.SOFT_AMBER,
        ),
        (
            "03",
            "Prove the pipeline",
            "Package every dependency, validate every data product and document every phase so another team can rebuild it.",
            D.CORAL,
            D.SOFT_CORAL,
        ),
    ]
    for index, (number, title, body, accent, soft) in enumerate(cards):
        x = 0.65 + index * 3.95
        D.add_box(s, x, 2.02, 3.73, 3.55, fill=D.WHITE, line=D.LINE, radius=0.055)
        D.add_box(s, x, 2.02, 3.73, 0.085, fill=accent, line=None, radius=0.0)
        D.add_box(s, x + 0.25, 2.33, 0.62, 0.62, fill=soft, line=None, radius=0.5)
        D.add_text(
            s,
            number,
            x + 0.25,
            2.45,
            0.62,
            0.3,
            size=15,
            color=accent,
            bold=True,
            align=PP_ALIGN.CENTER,
        )
        D.add_text(s, title, x + 0.25, 3.14, 3.1, 0.42, size=18, color=D.INK, bold=True)
        D.add_text(
            s,
            body,
            x + 0.25,
            3.70,
            3.30,
            1.45,
            size=12.6,
            color=D.BODY,
            line_spacing=1.12,
        )

    D.add_box(s, 0.65, 5.88, 12.03, 0.72, fill=D.NAVY, line=None, radius=0.10)
    D.add_text(
        s,
        "Cloud-native is not a buzzword here: it is how we make the result reproducible.",
        0.92,
        6.06,
        11.5,
        0.35,
        size=13.5,
        color=D.WHITE,
        bold=True,
    )
    set_notes(s, 3)
    return s


def slide_scope(prs):
    s = new_slide(prs)
    D.set_bg(s, D.OFFWHITE)
    D.add_header(
        s,
        4,
        "03 \u00b7 SCOPE",
        "One pipeline, two users, one decision",
        subtitle="The boundary is deliberate: a pre-departure risk signal and an operations view, not a live dispatch optimiser.",
    )

    D.add_text(s, "IN SCOPE", 0.65, 2.02, 3.0, 0.25, size=9.5, color=D.TEAL_DARK, bold=True)
    D.add_bullets(
        s,
        [
            "Batch data products and validation",
            "Spark + Sedona geospatial enrichment",
            "Attempt-level failure-risk model",
            "FastAPI prediction and history API",
            "React driver and operations interface",
            "Docker Compose deployment",
        ],
        0.65,
        2.34,
        6.7,
        2.15,
        size=12.8,
        accent=D.TEAL,
        spacing=6,
    )

    D.add_text(s, "OUT OF SCOPE", 0.65, 4.60, 3.0, 0.25, size=9.5, color=D.CORAL, bold=True)
    D.add_bullets(
        s,
        [
            "Live traffic, weather and road closures",
            "A native driver mobile application",
            "Causal claims about why failures happen",
            "Production authentication, SLAs and autoscaling",
        ],
        0.65,
        4.92,
        6.7,
        1.45,
        size=12.8,
        accent=D.CORAL,
        spacing=6,
    )

    D.add_picture_cover(s, D.ASSETS / "map_aerial.jpg", 7.93, 1.84, 4.75, 4.55)
    D.add_box(s, 7.93, 5.02, 4.75, 1.37, fill=D.NAVY, line=None, radius=0.0)
    D.add_text(
        s,
        "THE BOUNDARY",
        8.16,
        5.19,
        2.2,
        0.22,
        size=8.5,
        color=D.TEAL,
        bold=True,
    )
    D.add_text(
        s,
        "Pre-departure prediction,\nnot live dispatch optimisation.",
        8.16,
        5.45,
        4.2,
        0.72,
        size=14,
        color=D.WHITE,
        bold=True,
        line_spacing=1.05,
    )
    D.add_photo_credit(s, "Photo: Unsplash", x=7.96, y=6.52, dark=False)
    set_notes(s, 4)
    return s


def slide_methodology(prs):
    s = new_slide(prs)
    D.set_bg(s, D.OFFWHITE)
    D.add_header(
        s,
        5,
        "04 \u00b7 METHODOLOGY",
        "Phase-gated, data-first, reproducible",
        subtitle="Every phase had a deliverable, a verification step and a journal entry. No phase was skipped.",
    )

    phases = [
        ("PHASE 01", "Contract &\narchitecture", "Scope, schemas, service boundaries and success criteria.", D.TEAL),
        ("PHASE 02", "Containerised\ninfrastructure", "Compose, healthchecks, volumes, .env and MinIO bootstrap.", D.TEAL_DARK),
        ("PHASE 03", "Data\nproducts", "Cleaning, generation, 41/41 checks and typed Parquet.", D.AMBER),
        ("PHASE 04", "Geospatial\n+ ML", "Spark + Sedona features; Spark MLlib GBT training.", D.CORAL),
        ("PHASE 05", "Serving &\nintegration", "FastAPI, MongoDB history, React/nginx and containers.", D.NAVY_3),
    ]
    for index, (phase, title, body, accent) in enumerate(phases):
        x = 0.65 + index * 2.41
        D.add_box(s, x, 2.02, 2.22, 3.05, fill=D.WHITE, line=D.LINE, radius=0.055)
        D.add_box(s, x, 2.02, 2.22, 0.075, fill=accent, line=None, radius=0.0)
        D.add_text(s, phase, x + 0.18, 2.26, 1.85, 0.22, size=8.2, color=accent, bold=True)
        D.add_text(
            s,
            title,
            x + 0.18,
            2.58,
            1.88,
            0.67,
            size=14,
            color=D.INK,
            bold=True,
            line_spacing=0.98,
        )
        D.add_text(
            s,
            body,
            x + 0.18,
            3.34,
            1.98,
            1.38,
            size=9.7,
            color=D.BODY,
            line_spacing=1.10,
        )

    D.add_box(s, 0.65, 5.42, 12.03, 1.04, fill=D.SOFT_TEAL, line="B9E6F2", radius=0.10)
    D.add_text(s, "THE GATE", 0.92, 5.58, 1.0, 0.22, size=8.5, color=D.TEAL_DARK, bold=True)
    D.add_text(
        s,
        "Deliverable  \u2192  verification  \u2192  journal entry",
        2.02,
        5.55,
        5.0,
        0.36,
        size=14.5,
        color=D.INK,
        bold=True,
    )
    D.add_text(
        s,
        "41/41 data checks  \u00b7  health-gated startup  \u00b7  live prediction persisted",
        7.42,
        5.58,
        5.0,
        0.32,
        size=10.2,
        color=D.BODY,
        bold=True,
    )
    D.add_text(
        s,
        "We did not start with a model. We started with schemas, lineage and a label that could be defended.",
        0.92,
        6.03,
        11.4,
        0.26,
        size=10.2,
        color=D.BODY,
    )
    set_notes(s, 5)
    return s

def slide_architecture(prs):
    s = new_slide(prs)
    D.set_bg(s, D.OFFWHITE)
    D.add_header(
        s,
        6,
        "05 \u00b7 ARCHITECTURE",
        "Five layers, one request path",
        subtitle="Containerised services on a shared Docker bridge network. Only the frontend is user-facing.",
    )

    layers = [
        ("01", "SOURCES", "Inputs", "Lecturer CSV + generated agents, routes, GPS and attempts.", D.TEAL, D.SOFT_TEAL),
        ("02", "OBJECT STORE", "MinIO", "raw \u00b7 processed \u00b7 models\nS3-compatible object storage", D.TEAL_DARK, D.SOFT_TEAL),
        ("03", "BATCH", "Spark + Sedona", "Spark 3.5.1\nSedona 1.6.1\nSpark MLlib GBT", D.AMBER, D.SOFT_AMBER),
        ("04", "ONLINE", "FastAPI", "/health /predict /history\nMongoDB prediction history", D.CORAL, D.SOFT_CORAL),
        ("05", "EXPERIENCE", "React + nginx", "Driver app + ops dashboard\nuser-facing on :3001", D.NAVY_3, "E9EEF4"),
    ]
    for index, (number, label, title, body, accent, soft) in enumerate(layers):
        x = 0.68 + index * 2.45
        D.add_box(s, x, 2.02, 2.15, 3.40, fill=D.WHITE, line=D.LINE, radius=0.055)
        D.add_box(s, x, 2.02, 2.15, 0.075, fill=accent, line=None, radius=0.0)
        D.add_chip(s, number, x + 1.47, 2.20, 0.48, 0.26, fill=soft, color=accent, size=8.5)
        D.add_text(s, label, x + 0.18, 2.28, 1.25, 0.22, size=7.8, color=accent, bold=True)
        D.add_text(s, title, x + 0.18, 2.63, 1.82, 0.62, size=14.5, color=D.INK, bold=True, line_spacing=0.96)
        D.add_text(s, body, x + 0.18, 3.35, 1.82, 1.62, size=9.5, color=D.BODY, line_spacing=1.12)

    for x in (2.86, 5.31, 7.76, 10.21):
        D.add_arrow(s, x, 3.52, 0.22, 0.18, color=D.TEAL, direction="right")

    D.add_box(s, 0.68, 5.80, 12.0, 0.76, fill=D.NAVY, line=None, radius=0.10)
    D.add_text(
        s,
        "Only :3001 is user-facing  \u00b7  nginx proxies /api  \u00b7  service-name DNS inside lastmile-net",
        0.94,
        5.99,
        11.45,
        0.32,
        size=11.8,
        color=D.WHITE,
        bold=True,
    )
    set_notes(s, 6)
    return s


def slide_infrastructure(prs):
    s = new_slide(prs)
    D.add_picture_cover(s, D.ASSETS / "cloud_bg.jpg", 0, 0, D.SLIDE_W, D.SLIDE_H)
    D.add_header(
        s,
        7,
        "06 \u00b7 INFRASTRUCTURE",
        "Cloud-native by construction",
        subtitle="Docker Compose gives us isolation, repeatable startup and a clear separation between the always-on app and heavy processing.",
        dark=True,
    )

    cards = [
        ("01", "ONE COMMAND", "Compose brings up the app, storage, model bootstrap and health-gated dependencies."),
        ("02", "STATE THAT SURVIVES", "Named volumes preserve MinIO and MongoDB state; configuration lives in .env."),
        ("03", "PROFILES, NOT CLUTTER", "The Spark cluster is opt-in. The demo path stays lightweight and always available."),
    ]
    for index, (number, title, body) in enumerate(cards):
        x = 0.65 + index * 3.90
        D.add_box(s, x, 2.05, 3.66, 2.10, fill=D.NAVY, line="2A4563", radius=0.07)
        D.add_text(s, number, x + 0.22, 2.22, 0.45, 0.25, size=9, color=D.TEAL, bold=True)
        D.add_text(s, title, x + 0.22, 2.50, 3.15, 0.3, size=11.5, color=D.WHITE, bold=True)
        D.add_text(s, body, x + 0.22, 2.92, 3.18, 0.95, size=10.6, color="C6D6E4", line_spacing=1.14)

    D.add_text(s, "THE STACK", 1.12, 4.48, 2.0, 0.24, size=8.5, color=D.TEAL, bold=True)
    s.shapes.add_picture(str(D.ASSETS / "tech_strip.png"), Inches(1.12), Inches(4.78), Inches(11.08), Inches(1.80))
    D.add_photo_credit(s, "Photo: Unsplash  \u00b7  Logos: official project marks, used for identification", x=1.12, y=6.68, dark=True)
    set_notes(s, 7)
    return s


def slide_data(prs):
    s = new_slide(prs)
    D.set_bg(s, D.OFFWHITE)
    D.add_header(
        s,
        8,
        "07 \u00b7 DATA & STORAGE",
        "Raw stays raw. Everything else is traceable.",
        subtitle="MinIO holds the data lake; MongoDB holds application state. Those roles are deliberately separate.",
    )

    D.add_text(s, "OBJECT STORAGE", 0.65, 2.02, 2.6, 0.22, size=8.8, color=D.TEAL_DARK, bold=True)
    buckets = [
        ("RAW", "Original CSV \u00b7 schemas \u00b7 manifests", "112 MB", D.TEAL_DARK, D.SOFT_TEAL),
        ("PROCESSED", "Typed Parquet \u00b7 geospatial outputs", "201 MB", D.AMBER, D.SOFT_AMBER),
        ("MODELS", "Spark MLlib artifact", "180 KB", D.CORAL, D.SOFT_CORAL),
    ]
    for index, (name, desc, size, accent, soft) in enumerate(buckets):
        y = 2.32 + index * 1.12
        D.add_box(s, 0.65, y, 3.63, 0.98, fill=D.WHITE, line=D.LINE, radius=0.07)
        D.add_box(s, 0.65, y, 0.08, 0.98, fill=accent, line=None, radius=0.0)
        D.add_text(s, name, 0.88, y + 0.13, 1.6, 0.25, size=10.5, color=D.INK, bold=True)
        D.add_text(s, desc, 0.88, y + 0.46, 2.3, 0.28, size=8.3, color=D.MUTED)
        D.add_chip(s, size, 3.43, y + 0.30, 0.68, 0.32, fill=soft, color=accent, size=8.5)
    D.add_text(
        s,
        "Immutable inputs \u00b7 typed intermediates \u00b7 versioned models",
        0.65,
        5.82,
        3.65,
        0.48,
        size=9.2,
        color=D.MUTED,
        italic=True,
    )

    D.add_text(s, "DATA PRODUCTS", 4.62, 2.02, 2.6, 0.22, size=8.8, color=D.TEAL_DARK, bold=True)
    metrics = [
        ("43,739", "clean deliveries"),
        ("1,030,497", "GPS points"),
        ("46,383", "delivery attempts"),
        ("42,583", "geo-valid attempts"),
        ("17,545", "routes"),
        ("41 / 41", "validation checks"),
    ]
    for index, (value, label) in enumerate(metrics):
        col = index % 3
        row = index // 3
        x = 4.62 + col * 2.70
        y = 2.32 + row * 1.12
        D.add_box(s, x, y, 2.52, 0.98, fill=D.WHITE, line=D.LINE, radius=0.07)
        D.add_text(s, value, x + 0.17, y + 0.15, 2.18, 0.38, size=18.5, color=D.INK, bold=True)
        D.add_text(s, label, x + 0.17, y + 0.59, 2.15, 0.24, size=8.8, color=D.MUTED)

    D.add_text(s, "WHY IT IS TRUSTWORTHY", 4.62, 4.62, 3.0, 0.22, size=8.8, color=D.TEAL_DARK, bold=True)
    D.add_bullets(
        s,
        [
            "41/41 validation checks pass before training",
            "Synthetic records carry is_synthetic = 1",
            "Spark reads every table locally and from MinIO over S3A",
        ],
        4.62,
        4.95,
        7.75,
        1.05,
        size=10.7,
        accent=D.TEAL,
        spacing=4,
    )

    D.add_box(s, 4.62, 6.08, 8.05, 0.56, fill=D.NAVY, line=None, radius=0.08)
    D.add_text(
        s,
        "MinIO = data lake     \u00b7     MongoDB = prediction history, not analytics",
        4.86,
        6.22,
        7.6,
        0.25,
        size=10.5,
        color=D.WHITE,
        bold=True,
    )
    set_notes(s, 8)
    return s


def slide_geospatial(prs):
    s = new_slide(prs)
    D.set_bg(s, D.NAVY)
    D.add_header(
        s,
        9,
        "08 \u00b7 GEOSPATIAL",
        "From GPS noise to spatial evidence",
        subtitle="Spark 3.5.1 and Sedona 1.6.1 reconstruct movement, aggregate zones and find failure hotspots.",
        dark=True,
    )
    s.shapes.add_picture(str(D.ASSETS / "logo_sedona.png"), Inches(12.04), Inches(0.39), Inches(0.54), Inches(0.54))

    steps = [
        ("GPS POINTS", "1,030,497", "raw traces", D.TEAL),
        ("SEGMENTS", "987,914", "distance, speed, bearing", D.TEAL),
        ("ATTEMPT PATHS", "42,583", "post-attempt reconstructions", D.AMBER),
        ("ZONES", "145", "spatial aggregates", D.AMBER),
        ("HOTSPOTS", "40", "18 Critical \u00b7 22 High", D.CORAL),
    ]
    for index, (label, value, note, accent) in enumerate(steps):
        x = 0.68 + index * 2.45
        D.add_box(s, x, 2.02, 2.15, 1.56, fill=D.NAVY_2, line=D.NAVY_3, radius=0.07)
        D.add_text(s, label, x + 0.16, 2.17, 1.82, 0.22, size=7.8, color=accent, bold=True)
        D.add_text(s, value, x + 0.16, 2.47, 1.82, 0.44, size=20, color=D.WHITE, bold=True)
        D.add_text(s, note, x + 0.16, 2.98, 1.84, 0.35, size=8.4, color="A9C0D2", line_spacing=1.0)
    for x in (2.86, 5.31, 7.76, 10.21):
        D.add_arrow(s, x, 2.69, 0.22, 0.18, color=D.AMBER, direction="right")

    D.add_box(s, 0.65, 4.03, 6.12, 2.03, fill=D.NAVY_2, line=D.NAVY_3, radius=0.08)
    D.add_text(s, "WHAT SEDONA ADDS", 0.88, 4.20, 2.5, 0.22, size=8.5, color=D.TEAL, bold=True)
    D.add_bullets(
        s,
        [
            "Spatial joins and geometry types on Spark",
            "Distance, duration, speed and bearing per segment",
            "5 km hotspot radius with a 10-attempt minimum",
        ],
        0.88,
        4.52,
        5.55,
        1.30,
        size=10.7,
        color="D5E3EE",
        accent=D.TEAL,
        spacing=6,
    )

    D.add_box(s, 7.02, 4.03, 5.66, 2.03, fill=D.NAVY_2, line=D.CORAL, line_width=1.0, radius=0.08)
    D.add_text(s, "LEAKAGE GUARD", 7.25, 4.20, 2.5, 0.22, size=8.5, color=D.CORAL, bold=True)
    D.add_text(
        s,
        "attempt_spatial_features contains only pre-departure geometry, planned route and zone density.",
        7.25,
        4.52,
        5.10,
        0.64,
        size=10.8,
        color=D.WHITE,
        bold=True,
        line_spacing=1.10,
    )
    D.add_text(
        s,
        "The failure label \u2014 and any post-attempt trajectory feature \u2014 is joined later, only for training and evaluation.",
        7.25,
        5.23,
        5.10,
        0.66,
        size=9.6,
        color="B8CCDC",
        line_spacing=1.10,
    )
    set_notes(s, 9)
    return s


def slide_hotspots(prs):
    s = new_slide(prs)
    D.set_bg(s, D.OFFWHITE)
    D.add_header(
        s,
        10,
        "09 \u00b7 SPATIAL INSIGHT",
        "Where failure risk concentrates",
        subtitle="40 hotspots across 145 zones: 18 Critical and 22 High. The visual is for triage, not blame.",
    )

    picture = s.shapes.add_picture(
        str(D.ASSETS / "hotspot_map.png"), Inches(0.65), Inches(1.94), Inches(7.85), Inches(4.54)
    )
    picture.crop_top = 0.075

    panel_x = 8.70
    D.add_text(s, "HOTSPOT MIX", panel_x, 1.94, 2.8, 0.22, size=8.8, color=D.TEAL_DARK, bold=True)
    stats = [
        ("18", "Critical zones", D.SOFT_CORAL, D.CORAL),
        ("22", "High zones", D.SOFT_AMBER, D.AMBER),
        ("40", "Total hotspots", D.SOFT_TEAL, D.TEAL_DARK),
    ]
    for index, (value, label, soft, accent) in enumerate(stats):
        y = 2.23 + index * 0.67
        D.add_box(s, panel_x, y, 3.98, 0.57, fill=soft, line=None, radius=0.10)
        D.add_text(s, value, panel_x + 0.18, y + 0.09, 0.75, 0.34, size=18, color=accent, bold=True)
        D.add_text(s, label, panel_x + 1.02, y + 0.17, 2.7, 0.25, size=10.2, color=D.BODY, bold=True)

    D.add_text(s, "HOW TO READ IT", panel_x, 4.40, 2.8, 0.22, size=8.8, color=D.TEAL_DARK, bold=True)
    D.add_bullets(
        s,
        [
            "Critical zones need dispatch support and route review.",
            "Small zones are noisy; the 10-attempt minimum protects the ranking.",
            "Hotspots are descriptive, not causal.",
        ],
        panel_x,
        4.72,
        3.96,
        1.45,
        size=10.2,
        accent=D.TEAL,
        spacing=6,
    )
    D.add_text(
        s,
        "Use for triage, not blame.",
        panel_x,
        6.19,
        3.95,
        0.30,
        size=13,
        color=D.INK,
        bold=True,
    )
    D.add_text(
        s,
        "Source: failure_hotspots.parquet  \u00b7  5 km radius  \u00b7  \u226510 primary attempts",
        0.65,
        6.62,
        7.85,
        0.18,
        size=7.6,
        color=D.MUTED,
        italic=True,
    )
    set_notes(s, 10)
    return s



def slide_model(prs):
    s = new_slide(prs)
    D.set_bg(s, D.OFFWHITE)
    D.add_header(
        s,
        11,
        "10 \u00b7 MODEL",
        "A simple model, trained on pre-departure facts",
        subtitle="Gradient Boosted Trees in Spark MLlib  \u00b7  10 features  \u00b7  34,163 train / 8,420 test",
    )

    groups = [
        ("PLACE", ["store_drop_distance_km", "cell_area_km2"], D.TEAL, D.SOFT_TEAL),
        ("DEMAND", ["zone_attempt_count", "zone_primary_attempts", "zone densities"], D.AMBER, D.SOFT_AMBER),
        ("ROUTE", ["route_stop_count", "route_planned_distance_km", "route_planned_duration_min"], D.CORAL, D.SOFT_CORAL),
        ("DATA QUALITY", ["is_synthetic"], D.NAVY_3, "E9EEF4"),
    ]
    for index, (title, features, accent, soft) in enumerate(groups):
        col = index % 2
        row = index // 2
        x = 0.65 + col * 3.62
        y = 2.02 + row * 1.67
        D.add_box(s, x, y, 3.45, 1.52, fill=D.WHITE, line=D.LINE, radius=0.07)
        D.add_box(s, x, y, 0.075, 1.52, fill=accent, line=None, radius=0.0)
        D.add_text(s, title, x + 0.22, y + 0.15, 2.9, 0.23, size=8.8, color=accent, bold=True)
        D.add_text(
            s,
            "\n".join(features),
            x + 0.22,
            y + 0.47,
            2.96,
            0.92,
            size=8.6,
            color=D.BODY,
            font=D.MONO,
            line_spacing=1.10,
        )

    D.add_box(s, 7.93, 2.02, 4.75, 3.17, fill=D.NAVY, line=None, radius=0.08)
    D.add_text(s, "MODEL CHOICE", 8.18, 2.22, 2.3, 0.22, size=8.3, color=D.TEAL, bold=True)
    D.add_text(s, "Gradient Boosted\nTrees", 8.18, 2.53, 4.0, 0.82, size=23, color=D.WHITE, bold=True, line_spacing=0.94)
    D.add_text(
        s,
        "Tabular data, non-linear interactions, native to the Spark batch stack.",
        8.18,
        3.37,
        4.12,
        0.58,
        size=10.5,
        color="C6D6E4",
        line_spacing=1.10,
    )
    chips = [("34,163\ntrain", D.TEAL), ("8,420\ntest", D.AMBER), ("0.07 MB\nmodel", D.CORAL)]
    for index, (label, accent) in enumerate(chips):
        x = 8.18 + index * 1.40
        D.add_box(s, x, 4.20, 1.26, 0.70, fill=D.NAVY_2, line=accent, line_width=0.8, radius=0.10)
        D.add_text(
            s,
            label,
            x + 0.10,
            4.30,
            1.06,
            0.50,
            size=8.2,
            color=D.WHITE,
            bold=True,
            align=PP_ALIGN.CENTER,
            line_spacing=0.96,
        )

    D.add_box(s, 0.65, 5.58, 12.03, 0.86, fill=D.SOFT_TEAL, line="B9E6F2", radius=0.09)
    D.add_text(s, "LEAKAGE GUARD", 0.90, 5.74, 1.5, 0.22, size=8.3, color=D.TEAL_DARK, bold=True)
    D.add_text(
        s,
        "The label is joined only after the feature table is built. No post-attempt GPS features enter the model.",
        2.22,
        5.70,
        10.0,
        0.36,
        size=12.2,
        color=D.INK,
        bold=True,
    )
    set_notes(s, 11)
    return s


def slide_results(prs):
    s = new_slide(prs)
    D.set_bg(s, D.OFFWHITE)
    D.add_header(
        s,
        12,
        "11 \u00b7 RESULTS",
        "Better than chance, not production-perfect",
        subtitle="Held-out test set: 8,420 attempts  \u00b7  positive rate 17.77%  \u00b7  no accuracy theatre.",
    )

    s.shapes.add_picture(
        str(D.ASSETS / "metrics_chart.png"), Inches(0.65), Inches(1.92), Inches(7.42), Inches(2.97)
    )

    metrics = [
        ("PR-AUC", "0.214", "vs 0.178 positive-rate baseline", D.SOFT_TEAL, D.TEAL_DARK),
        ("ROC-AUC", "0.573", "vs 0.500 random ranking", D.SOFT_AMBER, D.AMBER),
    ]
    for index, (name, value, note, soft, accent) in enumerate(metrics):
        y = 1.92 + index * 0.82
        D.add_box(s, 8.36, y, 4.32, 0.72, fill=soft, line=None, radius=0.09)
        D.add_text(s, name, 8.55, y + 0.12, 1.1, 0.22, size=8.6, color=accent, bold=True)
        D.add_text(s, value, 9.42, y + 0.10, 1.2, 0.37, size=20, color=D.INK, bold=True)
        D.add_text(s, note, 10.32, y + 0.20, 2.20, 0.32, size=7.8, color=D.MUTED)

    D.add_text(s, "INTERPRETATION", 8.36, 3.72, 2.6, 0.22, size=8.6, color=D.TEAL_DARK, bold=True)
    D.add_bullets(
        s,
        [
            "About 20% PR-AUC lift over the base rate",
            "Modest ranking power, not automation-grade",
            "Useful as triage support, not a verdict",
        ],
        8.36,
        4.02,
        4.27,
        1.10,
        size=9.8,
        accent=D.TEAL,
        spacing=5,
    )

    D.add_box(s, 0.65, 5.12, 5.38, 1.55, fill=D.SOFT_CORAL, line="F6C9D4", radius=0.08)
    D.add_text(s, "WHAT WE DO NOT CLAIM", 0.90, 5.28, 2.8, 0.22, size=8.4, color=D.CORAL, bold=True)
    D.add_text(
        s,
        "This is not production-ready. It needs stronger features, temporal validation and calibration before operational use.",
        0.90,
        5.60,
        4.86,
        0.82,
        size=10.4,
        color=D.BODY,
        line_spacing=1.10,
    )

    D.add_box(s, 6.28, 5.12, 6.40, 1.55, fill=D.WHITE, line=D.LINE, radius=0.08)
    D.add_text(s, "WHY ACCURACY IS MISLEADING", 6.53, 5.28, 3.6, 0.22, size=8.4, color=D.TEAL_DARK, bold=True)
    D.add_text(
        s,
        "About 82% of attempts succeed. A majority-class model would score 82% accuracy and still be useless for finding risk.",
        6.53,
        5.60,
        5.86,
        0.82,
        size=10.4,
        color=D.BODY,
        line_spacing=1.10,
    )
    D.add_text(
        s,
        "Source: ml/reports/metrics_5.json  \u00b7  held-out test split",
        0.65,
        6.86,
        7.0,
        0.18,
        size=7.5,
        color=D.MUTED,
        italic=True,
    )
    set_notes(s, 12)
    return s


def slide_demo(prs):
    s = new_slide(prs)
    D.set_bg(s, D.NAVY)
    D.add_header(
        s,
        13,
        "12 \u00b7 LIVE DEMO",
        "Follow the request from container to decision",
        subtitle="Read-only walkthrough  \u00b7  existing artifacts  \u00b7  no heavy pipeline run.",
        dark=True,
    )
    D.add_chip(s, "LIVE SYSTEM", 11.50, 0.55, 1.18, 0.32, fill=D.CORAL, color=D.WHITE, size=8.2)

    steps = [
        ("01", "PLATFORM", "docker compose ps", ":8000/health", "health + model_loaded", D.TEAL),
        ("02", "OBJECT STORE", "MinIO :9001", "raw \u00b7 processed \u00b7 models", "bucket sizes + model prefix", D.TEAL),
        ("03", "APP STATE", "MongoDB :27018", "lastmile.predictions", "prediction history", D.AMBER),
        ("04", "PROCESSING", "Spark UI :8080", "optional profile", "not needed for the demo", D.AMBER),
        ("05", "DECISION", "App :3001", "predict \u2192 history", "probability + risk band", D.CORAL),
    ]
    for index, (number, title, command, note, note2, accent) in enumerate(steps):
        x = 0.68 + index * 2.45
        D.add_box(s, x, 2.02, 2.15, 3.42, fill=D.NAVY_2, line=D.NAVY_3, radius=0.07)
        D.add_box(s, x, 2.02, 2.15, 0.075, fill=accent, line=None, radius=0.0)
        D.add_text(s, number, x + 0.17, 2.20, 0.45, 0.25, size=10, color=accent, bold=True)
        D.add_text(s, title, x + 0.17, 2.50, 1.82, 0.50, size=11.5, color=D.WHITE, bold=True, line_spacing=0.98)
        D.add_text(
            s,
            command,
            x + 0.17,
            3.10,
            1.82,
            0.42,
            size=8.3,
            color=D.TEAL,
            bold=True,
            font=D.MONO,
            line_spacing=1.03,
        )
        D.add_text(s, note, x + 0.17, 3.63, 1.82, 0.50, size=8.7, color="C6D6E4", line_spacing=1.04)
        D.add_text(s, note2, x + 0.17, 4.40, 1.82, 0.52, size=8.4, color="8FB3C9", italic=True, line_spacing=1.04)

    D.add_box(s, 0.68, 5.72, 11.99, 0.94, fill=D.NAVY_2, line=D.CORAL, line_width=0.9, radius=0.09)
    D.add_text(s, "IF SOMETHING FAILS", 0.94, 5.90, 1.9, 0.22, size=8.2, color=D.CORAL, bold=True)
    D.add_text(
        s,
        "Show /health and /history. Do not debug live.  Expected verification: probability_failure 0.2181 \u00b7 risk_band Low.",
        2.44,
        5.84,
        9.82,
        0.48,
        size=10.6,
        color=D.WHITE,
        bold=True,
        line_spacing=1.05,
    )
    set_notes(s, 13)
    return s


def slide_value(prs):
    s = new_slide(prs)
    D.set_bg(s, D.OFFWHITE)
    D.add_header(
        s,
        14,
        "13 \u00b7 WHAT IT DELIVERS",
        "A decision-support prototype, end to end",
        subtitle="Verified behavior, not marketing claims.",
    )

    D.add_box(s, 0.65, 2.02, 5.88, 3.65, fill=D.WHITE, line=D.LINE, radius=0.07)
    D.add_text(s, "EVIDENCE", 0.92, 2.24, 2.0, 0.22, size=8.8, color=D.TEAL_DARK, bold=True)
    D.add_text(s, "What we verified", 0.92, 2.56, 4.8, 0.38, size=18.5, color=D.INK, bold=True)
    D.add_bullets(
        s,
        [
            "41/41 data validation checks passed",
            "All four demo services healthy",
            "Live prediction persisted to MongoDB",
            "Rebuildable from Compose + .env",
        ],
        0.92,
        3.18,
        5.00,
        2.10,
        size=12.3,
        accent=D.TEAL,
        bullet="\u2713",
        spacing=10,
    )

    D.add_box(s, 6.80, 2.02, 5.88, 3.65, fill=D.WHITE, line=D.LINE, radius=0.07)
    D.add_text(s, "OPERATIONAL VALUE", 7.07, 2.24, 2.8, 0.22, size=8.8, color=D.AMBER, bold=True)
    D.add_text(s, "Why it matters", 7.07, 2.56, 4.8, 0.38, size=18.5, color=D.INK, bold=True)
    D.add_bullets(
        s,
        [
            "Earlier attempt-level triage",
            "Spatial prioritisation for supervisors",
            "Auditable data and model artifacts",
            "Portable container deployment",
        ],
        7.07,
        3.18,
        5.00,
        2.10,
        size=12.3,
        accent=D.AMBER,
        bullet="\u2192",
        spacing=10,
    )

    D.add_box(s, 0.65, 5.95, 12.03, 0.72, fill=D.NAVY, line=None, radius=0.09)
    D.add_text(
        s,
        "We can claim a working system. We cannot yet claim measured business savings.",
        0.92,
        6.13,
        11.4,
        0.34,
        size=13,
        color=D.WHITE,
        bold=True,
    )
    set_notes(s, 14)
    return s


def slide_limitations(prs):
    s = new_slide(prs)
    D.set_bg(s, D.OFFWHITE)
    D.add_header(
        s,
        15,
        "14 \u00b7 LIMITS & NEXT",
        "What is missing, and what comes next",
        subtitle="The prototype is complete, but the production path is explicit.",
    )

    D.add_box(s, 0.65, 2.02, 5.88, 3.55, fill=D.WHITE, line=D.LINE, radius=0.07)
    D.add_text(s, "CURRENT LIMITS", 0.92, 2.22, 2.8, 0.22, size=8.8, color=D.CORAL, bold=True)
    D.add_bullets(
        s,
        [
            "ROC-AUC 0.573: modest ranking power",
            "GPS data is partly synthetic",
            "Hotspots are descriptive, not causal",
            "Batch, not streaming; no live traffic or weather",
            "No auth, monitoring or high availability",
        ],
        0.92,
        2.58,
        5.00,
        2.74,
        size=11.0,
        accent=D.CORAL,
        spacing=7,
    )

    D.add_box(s, 6.80, 2.02, 5.88, 3.55, fill=D.WHITE, line=D.LINE, radius=0.07)
    D.add_text(s, "NEXT STEPS", 7.07, 2.22, 2.8, 0.22, size=8.8, color=D.TEAL_DARK, bold=True)
    D.add_bullets(
        s,
        [
            "Temporal train/test split and calibration",
            "Real telematics, traffic and weather",
            "Drift and performance monitoring",
            "Dispatch integration with a controlled pilot",
            "Auth, observability and managed containers",
        ],
        7.07,
        2.58,
        5.00,
        2.74,
        size=11.0,
        accent=D.TEAL,
        bullet="\u2192",
        spacing=7,
    )

    D.add_text(s, "MATURITY PATH", 0.65, 5.82, 2.2, 0.22, size=8.5, color=D.MUTED, bold=True)
    stages = [
        ("PROTOTYPE", "verified now", D.SOFT_TEAL, D.TEAL_DARK),
        ("PILOT", "next milestone", D.SOFT_AMBER, D.AMBER),
        ("PRODUCTION", "later", "E9EEF4", D.MUTED),
    ]
    for index, (label, note, soft, accent) in enumerate(stages):
        x = 0.65 + index * 2.10
        D.add_box(s, x, 6.12, 1.82, 0.56, fill=soft, line=None, radius=0.10)
        D.add_text(s, label, x + 0.12, 6.18, 1.56, 0.22, size=8.2, color=accent, bold=True)
        D.add_text(s, note, x + 0.12, 6.40, 1.56, 0.20, size=7.4, color=D.BODY)
        if index < 2:
            D.add_arrow(s, x + 1.86, 6.30, 0.18, 0.16, color=D.LINE, direction="right")
    D.add_text(
        s,
        "The next milestone is a temporal validation plus real-telemetry pilot.",
        7.10,
        6.22,
        5.55,
        0.34,
        size=10.4,
        color=D.BODY,
        bold=True,
    )
    set_notes(s, 15)
    return s


def slide_conclusion(prs):
    s = new_slide(prs)
    D.add_picture_cover(s, D.ASSETS / "cloud_bg.jpg", 0, 0, D.SLIDE_W, D.SLIDE_H)
    D.add_header(
        s,
        16,
        "15 \u00b7 CONCLUSION",
        "Three things to remember",
        dark=True,
    )

    cards = [
        ("01", "CLOUD-NATIVE PIPELINE", "MinIO, Spark/Sedona, FastAPI, MongoDB and React, all containerised.", D.TEAL),
        ("02", "SPATIAL EVIDENCE", "145 zones \u2192 40 hotspots \u2192 a clear view for operations.", D.AMBER),
        ("03", "HONEST ML", "A real pre-departure signal, with a clear path to stronger evidence.", D.CORAL),
    ]
    for index, (number, title, body, accent) in enumerate(cards):
        x = 0.65 + index * 3.95
        D.add_box(s, x, 2.02, 3.72, 2.38, fill=D.NAVY, line="2A4563", radius=0.08)
        D.add_box(s, x, 2.02, 3.72, 0.075, fill=accent, line=None, radius=0.0)
        D.add_text(s, number, x + 0.24, 2.20, 0.55, 0.25, size=9.5, color=accent, bold=True)
        D.add_text(s, title, x + 0.24, 2.55, 3.15, 0.30, size=10.4, color=D.WHITE, bold=True)
        D.add_text(s, body, x + 0.24, 3.02, 3.10, 1.02, size=11.3, color="C6D6E4", line_spacing=1.12)

    D.add_line(s, 0.65, 5.15, 12.68, 5.15, color=D.TEAL, width=1.4)
    D.add_text(s, "Thank you.", 0.65, 5.42, 5.2, 0.78, size=36, color=D.WHITE, bold=True)
    D.add_text(s, "Questions?", 6.10, 5.50, 3.6, 0.55, size=23, color=D.TEAL, bold=True)
    D.add_text(
        s,
        "NANA IVANA  \u00b7  ENOW EWEH\nLastMile Optimizer  \u00b7  live demo still open at localhost:3001",
        8.10,
        5.40,
        4.55,
        0.76,
        size=10.1,
        color="B8CCDC",
        align=PP_ALIGN.RIGHT,
        line_spacing=1.12,
    )
    set_notes(s, 16)
    return s


def main() -> None:
    prs = Presentation()
    prs.slide_width = Inches(D.SLIDE_W)
    prs.slide_height = Inches(D.SLIDE_H)
    prs.core_properties.title = "LastMile Optimizer - Cloud Computing and Virtualisation"
    prs.core_properties.author = "NANA IVANA and ENOW EWEH"
    prs.core_properties.subject = "Cloud-native last-mile delivery risk prediction"
    prs.core_properties.keywords = "cloud, docker, spark, sedona, minio, mongodb, fastapi, react"

    slide_title(prs)
    slide_problem(prs)
    slide_objectives(prs)
    slide_scope(prs)
    slide_methodology(prs)
    slide_architecture(prs)
    slide_infrastructure(prs)
    slide_data(prs)
    slide_geospatial(prs)
    slide_hotspots(prs)
    slide_model(prs)
    slide_results(prs)
    slide_demo(prs)
    slide_value(prs)
    slide_limitations(prs)
    slide_conclusion(prs)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(OUT)
    print(f"wrote {OUT} with {len(prs.slides)} slides")


if __name__ == "__main__":
    main()
