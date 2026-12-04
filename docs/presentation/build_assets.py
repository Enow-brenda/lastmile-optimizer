"""Generate the visual assets used by the LastMile Optimizer presentation.

The script is intentionally deterministic: it reads the committed Phase 4
outputs and the downloaded royalty-free photos, then writes PNG/JPG assets into
docs/presentation/assets. It does not modify project data.
"""

from __future__ import annotations

import glob
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
ASSETS = Path(__file__).resolve().parent / "assets"
GEO = ROOT / "data" / "generated" / "geospatial"

NAVY = "#0B1F3A"
NAVY_2 = "#122D4D"
TEAL = "#00B4D8"
AMBER = "#F4A261"
CORAL = "#EF476F"
OFFWHITE = "#F8FAFC"
MUTED = "#8FB3C9"

plt.rcParams.update(
    {
        "font.family": "Segoe UI",
        "font.size": 11,
        "axes.edgecolor": MUTED,
        "axes.labelcolor": OFFWHITE,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "text.color": OFFWHITE,
    }
)


def read_parquet(name: str) -> pd.DataFrame:
    files = glob.glob(str(GEO / f"{name}.parquet" / "*.parquet"))
    if not files:
        raise FileNotFoundError(f"No parquet part found for {name}")
    return pd.read_parquet(files[0])


def fit_image(src: Path, size: tuple[int, int]) -> Image.Image:
    image = Image.open(src).convert("RGB")
    w, h = image.size
    target_w, target_h = size
    scale = max(target_w / w, target_h / h)
    image = image.resize((int(w * scale) + 1, int(h * scale) + 1), Image.LANCZOS)
    left = (image.width - target_w) // 2
    top = (image.height - target_h) // 2
    return image.crop((left, top, left + target_w, top + target_h))


def gradient(size: tuple[int, int], stops: list[tuple[float, tuple[int, int, int, int]]]) -> Image.Image:
    """Vertical/horizontal gradient helper. Stops are (position, RGBA)."""
    w, h = size
    overlay = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    for x in range(w):
        p = x / max(w - 1, 1)
        for i in range(len(stops) - 1):
            p0, c0 = stops[i]
            p1, c1 = stops[i + 1]
            if p0 <= p <= p1:
                t = (p - p0) / max(p1 - p0, 1e-9)
                color = tuple(int(c0[j] + (c1[j] - c0[j]) * t) for j in range(4))
                draw.line([(x, 0), (x, h)], fill=color)
                break
    return overlay


def make_backgrounds() -> None:
    hero = fit_image(ASSETS / "hero_logistics.jpg", (2400, 1350))
    overlay = gradient(
        hero.size,
        [
            (0.0, (11, 31, 58, 242)),
            (0.48, (11, 31, 58, 198)),
            (0.78, (11, 31, 58, 92)),
            (1.0, (11, 31, 58, 40)),
        ],
    )
    bottom = gradient(
        hero.size,
        [
            (0.0, (11, 31, 58, 0)),
            (0.55, (11, 31, 58, 0)),
            (1.0, (11, 31, 58, 220)),
        ],
    )
    hero = Image.alpha_composite(hero.convert("RGBA"), overlay)
    hero = Image.alpha_composite(hero, bottom).convert("RGB")
    hero.save(ASSETS / "title_bg.jpg", quality=92)

    cloud = fit_image(ASSETS / "cloud_datacenter.jpg", (2400, 1350))
    overlay = Image.new("RGBA", cloud.size, (11, 31, 58, 168))
    cloud = Image.alpha_composite(cloud.convert("RGBA"), overlay)
    tint = Image.new("RGBA", cloud.size, (0, 180, 216, 18))
    cloud = Image.alpha_composite(cloud, tint).convert("RGB")
    cloud.save(ASSETS / "cloud_bg.jpg", quality=92)

    warehouse = fit_image(ASSETS / "warehouse.jpg", (1400, 1050))
    warehouse.save(ASSETS / "problem_image.jpg", quality=92)

    aerial = fit_image(ASSETS / "map_aerial.jpg", (1400, 1050))
    aerial.save(ASSETS / "geo_image.jpg", quality=92)


def make_sedona_icon() -> None:
    size = 256
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse((6, 6, size - 6, size - 6), fill=(0, 180, 216, 255))
    # Simple stylised geometry: a polygon and three vertices.
    points = [(64, 176), (108, 82), (190, 146)]
    draw.polygon(points, outline=(255, 255, 255, 255), width=10)
    for x, y in points:
        draw.ellipse((x - 12, y - 12, x + 12, y + 12), fill=(255, 255, 255, 255))
    draw.line([(96, 132), (156, 196)], fill=(255, 255, 255, 220), width=6)
    img.save(ASSETS / "logo_sedona.png")


def make_hotspot_map() -> None:
    zones = read_parquet("zone_features")
    hotspots = read_parquet("failure_hotspots").copy()
    hotspots["hotspot_tier"] = hotspots["hotspot_tier"].fillna("Normal")

    fig, ax = plt.subplots(figsize=(12, 7.5), dpi=200)
    fig.patch.set_facecolor(NAVY)
    ax.set_facecolor(NAVY)

    cmap = LinearSegmentedColormap.from_list("risk", ["#0E4D64", TEAL, AMBER, CORAL])
    norm = plt.Normalize(0.0, 0.45)

    ax.scatter(
        zones["centroid_lon"],
        zones["centroid_lat"],
        c=zones["primary_failure_rate"],
        cmap=cmap,
        norm=norm,
        s=22,
        alpha=0.55,
        linewidths=0,
        zorder=2,
    )

    tier_colors = {"Critical": CORAL, "High": AMBER}
    for tier, color in tier_colors.items():
        subset = hotspots[hotspots["hotspot_tier"] == tier]
        sizes = 90 + subset["hotspot_score"].to_numpy() * 95
        ax.scatter(
            subset["centroid_lon"],
            subset["centroid_lat"],
            s=sizes,
            c=color,
            edgecolors=OFFWHITE,
            linewidths=1.1,
            alpha=0.95,
            zorder=4,
            label=f"{tier} hotspot ({len(subset)})",
        )

    top = hotspots.nlargest(5, "hotspot_score")
    for _, row in top.iterrows():
        ax.annotate(
            f"{row['zone_id']}  ·  {row['primary_failure_rate']:.0%}",
            (row["centroid_lon"], row["centroid_lat"]),
            xytext=(10, 12),
            textcoords="offset points",
            color=OFFWHITE,
            fontsize=9.5,
            fontweight="600",
            bbox=dict(boxstyle="round,pad=0.28", fc=NAVY_2, ec=(1, 1, 1, 0.12), lw=0.6),
            arrowprops=dict(arrowstyle="-", color=(1, 1, 1, 0.35), lw=0.8),
            zorder=6,
        )

    mean_lat = float(zones["centroid_lat"].mean())
    ax.set_aspect(1.0 / np.cos(np.radians(mean_lat)))
    ax.grid(color="white", alpha=0.055, linewidth=0.7)
    for spine in ax.spines.values():
        spine.set_color((1, 1, 1, 0.12))

    ax.set_title(
        "Failure hotspots across the delivery network",
        loc="left",
        color=OFFWHITE,
        fontsize=19,
        fontweight="700",
        pad=16,
    )
    ax.text(
        0.0,
        1.015,
        "40 hotspot zones  ·  145 zones analysed  ·  17.77% primary failure rate",
        transform=ax.transAxes,
        color=MUTED,
        fontsize=10.5,
        va="bottom",
    )

    legend_items = [
        Line2D([0], [0], marker="o", color="none", markerfacecolor=TEAL, markeredgecolor="none", markersize=7, label="Zone centroid"),
        Line2D([0], [0], marker="o", color="none", markerfacecolor=CORAL, markeredgecolor=OFFWHITE, markersize=11, label="Critical hotspot (18)"),
        Line2D([0], [0], marker="o", color="none", markerfacecolor=AMBER, markeredgecolor=OFFWHITE, markersize=10, label="High hotspot (22)"),
    ]
    legend = ax.legend(
        handles=legend_items,
        loc="lower left",
        frameon=True,
        facecolor=NAVY_2,
        edgecolor=(1, 1, 1, 0.12),
        labelcolor=OFFWHITE,
        fontsize=9.5,
        borderpad=0.8,
    )
    legend.get_frame().set_alpha(0.92)

    stats = "18 Critical\n22 High\n40 hotspots"
    ax.text(
        0.985,
        0.965,
        stats,
        transform=ax.transAxes,
        ha="right",
        va="top",
        color=OFFWHITE,
        fontsize=10,
        linespacing=1.5,
        bbox=dict(boxstyle="round,pad=0.6", fc=NAVY_2, ec=(1, 1, 1, 0.12), lw=0.7),
    )

    fig.text(0.012, 0.015, "Source: Phase 4 Sedona output · failure_hotspots.parquet", color=MUTED, fontsize=8.5)
    fig.tight_layout(rect=(0, 0.035, 1, 1))
    fig.savefig(ASSETS / "hotspot_map.png", facecolor=NAVY, dpi=200)
    plt.close(fig)


def make_metrics_chart() -> None:
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4), dpi=200)
    fig.patch.set_facecolor(OFFWHITE)
    for ax in axes:
        ax.set_facecolor(OFFWHITE)

    panels = [
        {
            "title": "PR-AUC",
            "value": 0.214,
            "baseline": 0.1777,
            "baseline_label": "Positive rate 0.178",
            "limit": 0.40,
            "color": TEAL,
        },
        {
            "title": "ROC-AUC",
            "value": 0.573,
            "baseline": 0.5,
            "baseline_label": "Random 0.500",
            "limit": 0.80,
            "color": AMBER,
        },
    ]

    for ax, panel in zip(axes, panels):
        ax.bar([0], [panel["value"]], width=0.42, color=panel["color"], zorder=3)
        ax.axhline(panel["baseline"], color="#94A3B8", linestyle=(0, (4, 4)), linewidth=1.4, zorder=2)
        ax.text(
            0.26,
            panel["baseline"],
            panel["baseline_label"],
            color="#64748B",
            fontsize=9.5,
            va="bottom",
            ha="left",
        )
        ax.text(
            0,
            panel["value"] + panel["limit"] * 0.035,
            f"{panel['value']:.3f}",
            ha="center",
            va="bottom",
            color=NAVY,
            fontsize=15,
            fontweight="700",
        )
        ax.set_title(panel["title"], loc="left", color=NAVY, fontsize=16, fontweight="700", pad=12)
        ax.set_ylim(0, panel["limit"])
        ax.set_xlim(-0.55, 0.75)
        ax.set_xticks([])
        ax.tick_params(axis="y", colors="#64748B", labelsize=9)
        ax.grid(axis="y", color="#E2E8F0", linewidth=0.8, zorder=1)
        for spine in ax.spines.values():
            spine.set_visible(False)

    fig.suptitle(
        "Model performance on the held-out test set",
        x=0.012,
        y=0.98,
        ha="left",
        color=NAVY,
        fontsize=15,
        fontweight="700",
    )
    fig.text(
        0.012,
        0.01,
        "8,420 test attempts  ·  baseline is the positive-class rate for PR-AUC and random guessing for ROC-AUC",
        color="#64748B",
        fontsize=8.5,
    )
    fig.tight_layout(rect=(0, 0.04, 1, 0.92))
    fig.savefig(ASSETS / "metrics_chart.png", facecolor=OFFWHITE, dpi=200)
    plt.close(fig)


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    make_backgrounds()
    make_sedona_icon()
    make_hotspot_map()
    make_metrics_chart()
    print("assets written to", ASSETS)


if __name__ == "__main__":
    main()
