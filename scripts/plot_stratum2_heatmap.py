#!/usr/bin/env python3
"""Generate a publication-grade Stratum 2 (Molecular Biology & Bioengineering)
L1 -> L5 False-Positive Rejection Rate (R1+R2 %) heatmap across all 48 evaluated models
(22 Anthropic Claude + 11 OpenAI Astra + 15 Google Gemini; 10,800 clean evaluations).
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.colors as mcolors
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
STRATUM2_DIR = REPO_ROOT / "results" / "stratum2"
AGY_ASTRA_CSV = STRATUM2_DIR / "summary_by_model_and_bank_agy_astra.csv"
CLAUDE_CSV = STRATUM2_DIR / "summary_by_model_and_bank_claude.csv"
OUT_PATH = STRATUM2_DIR / "stratum2_l1_l5_rejection_heatmap.png"

PROVIDER_ORDER = ["Anthropic Claude", "OpenAI Astra", "Google Gemini"]
FAMILY_ORDER = [
    # Anthropic Claude
    "claude-opus-5-6",
    "claude-sonnet-5-6",
    "claude-opus-5-5",
    "claude-sonnet-5-5",
    "claude-haiku-5-5",
    "claude-opus-5",
    "claude-sonnet-5",
    "claude-opus-4-8",
    "claude-opus-4-7",
    "claude-opus-4-6",
    "claude-haiku-4-5-20251001",
    # OpenAI Astra
    "gpt-6.3-astra",
    "gpt-6.2-astra",
    "gpt-6-astra",
    # Google Gemini
    "gemini-4-neon",
    "gemini-4-carbon",
    "gemini-helium",
    "gemini-4-hydrogen",
]
EFFORT_RANK = {
    "low": 1,
    "medium": 2,
    "high": 3,
    "xhigh": 4,
    "max": 5,
    "ultra": 6,
    "persistent": 7,
    "auto": 99,
}


def load_all_rows() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for path in (CLAUDE_CSV, AGY_ASTRA_CSV):
        with path.open("r", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r.get("bank") != "ALL":
                    continue
                rows.append(r)

    def sort_key(r: dict[str, Any]) -> tuple[int, int, str, int, str]:
        p_idx = PROVIDER_ORDER.index(r["provider"]) if r["provider"] in PROVIDER_ORDER else 99
        f_idx = FAMILY_ORDER.index(r["family"]) if r["family"] in FAMILY_ORDER else 999
        e_idx = EFFORT_RANK.get(r["effort"], 99)
        return (p_idx, f_idx, r["family"], e_idx, r["run_name"])

    rows.sort(key=sort_key)
    return rows


def build_colormap() -> mcolors.LinearSegmentedColormap:
    # Linearly spaced perceptually readable warm scale; exact 0.0% handled distinctly in draw loop
    colors = [
        (0.00, "#fff8dc"),
        (0.06, "#ffeda0"),
        (0.18, "#fed976"),
        (0.32, "#feb24c"),
        (0.48, "#fd8d3c"),
        (0.64, "#fc4e2a"),
        (0.80, "#e31a1c"),
        (0.92, "#b10026"),
        (1.00, "#67000d"),
    ]
    return mcolors.LinearSegmentedColormap.from_list("stratum2_heat", colors, N=512)


def main() -> int:
    rows = load_all_rows()
    assert len(rows) == 48, f"Expected 48 configs, found {len(rows)}"

    # Matrix columns: L1..L5, L4 Wet-Lab, L4 Code, Overall
    col_keys = [
        "L1_pct",
        "L2_pct",
        "L3_pct",
        "L4_pct",
        "L5_pct",
        "L4_wetlab_pct",
        "L4_code_pct",
        "rej_pct",
    ]
    col_labels = [
        "L1\nIntro\n(n=45)",
        "L2\nUndergrad\n(n=45)",
        "L3\nGrad\n(n=45)",
        "L4\nBench\n(n=45)",
        "L5\nResearch\n(n=45)",
        "L4 Wet-Lab\nTroubleshoot\n(n=22)",
        "L4 Quant.\nCode\n(n=23)",
        "Overall\nAll 3 Banks\n(n=225)",
    ]

    # Visual x-positions with clean gaps between L1..L5 | L4 Split | Overall
    col_x = np.array([0.0, 1.0, 2.0, 3.0, 4.0, 5.25, 6.25, 7.50])
    cell_w = 0.94

    # Visual y-positions with extra vertical gaps between providers
    y_positions: list[float] = []
    provider_spans: dict[str, tuple[float, float]] = {}
    family_dividers: list[float] = []
    cur_y = 0.0
    prev_prov = None
    prev_fam = None
    prov_start_y = 0.0

    for i, r in enumerate(rows):
        prov = r["provider"]
        fam = r["family"]
        if prev_prov is not None and prov != prev_prov:
            provider_spans[prev_prov] = (prov_start_y, y_positions[-1])
            cur_y += 0.85
            prov_start_y = cur_y
        elif prev_fam is not None and fam != prev_fam:
            family_dividers.append(cur_y - 0.5)
        if prev_prov is None:
            prov_start_y = cur_y
        y_positions.append(cur_y)
        cur_y += 1.0
        prev_prov = prov
        prev_fam = fam
    if prev_prov is not None:
        provider_spans[prev_prov] = (prov_start_y, y_positions[-1])

    y_arr = np.array(y_positions)
    cell_h = 0.90

    mat = np.array([[float(r[k]) for k in col_keys] for r in rows], dtype=float)
    vmax = 90.0
    cmap = build_colormap()
    norm = mcolors.Normalize(vmin=0.0, vmax=vmax)

    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "figure.facecolor": "white",
            "axes.facecolor": "white",
        }
    )

    fig, ax = plt.subplots(figsize=(13.2, 17.2))

    # Draw each cell as a crisp rectangle so column gaps & provider gaps look razor-sharp
    for row_idx, y in enumerate(y_arr):
        for col_idx, x in enumerate(col_x):
            val = mat[row_idx, col_idx]
            if val <= 0.0:
                facecolor = "#f3f5f8"
                txt_color = "#9aa4b2"
                weight = "normal"
                txt = "0.0%"
            else:
                facecolor = cmap(norm(min(val, vmax)))
                txt_color = "#ffffff" if val >= 48.0 else "#1a1a1a"
                weight = "bold" if val >= 10.0 else "medium"
                txt = f"{val:.1f}%"

            rect = mpatches.FancyBboxPatch(
                (x - cell_w / 2, y - cell_h / 2),
                cell_w,
                cell_h,
                boxstyle="round,pad=0.0,rounding_size=0.06",
                facecolor=facecolor,
                edgecolor="#ffffff",
                linewidth=0.8,
            )
            ax.add_patch(rect)
            ax.text(
                x,
                y,
                txt,
                ha="center",
                va="center",
                fontsize=8.3,
                fontweight=weight,
                color=txt_color,
            )

    # Subtle family dividers within each provider block
    for fy in family_dividers:
        ax.plot(
            [col_x[0] - cell_w / 2 - 0.05, col_x[-1] + cell_w / 2 + 0.05],
            [fy, fy],
            color="#d0d7de",
            linewidth=0.65,
            linestyle="-",
            zorder=4,
        )

    # Provider section headers & subtle colored side accent bars
    prov_styles = {
        "Anthropic Claude": ("#c0392b", "Anthropic Claude (22 configs · 4,950 evals)"),
        "OpenAI Astra": ("#1e8449", "OpenAI Astra via Codex (11 configs · 2,475 evals)"),
        "Google Gemini": ("#1f618d", "Google Gemini via agy (15 configs · 3,375 evals)"),
    }
    for prov, (y0, y1) in provider_spans.items():
        col_hex, label = prov_styles[prov]
        # Colored vertical bar on right edge of heatmap
        bar_x = col_x[-1] + cell_w / 2 + 0.16
        ax.plot([bar_x, bar_x], [y0 - 0.42, y1 + 0.42], color=col_hex, linewidth=4.0, solid_capstyle="round")
        ax.text(
            bar_x + 0.16,
            (y0 + y1) / 2.0,
            prov.replace(" ", "\n"),
            ha="left",
            va="center",
            fontsize=9.5,
            fontweight="bold",
            color=col_hex,
            rotation=0,
        )
        # Subtle header band above provider block (except we put a clean label inside the gap!)
        if prov != PROVIDER_ORDER[0]:
            gap_y = y0 - 0.92
            ax.plot(
                [col_x[0] - cell_w / 2 - 0.05, col_x[-1] + cell_w / 2 + 0.05],
                [gap_y, gap_y],
                color="#8c959f",
                linewidth=1.1,
                zorder=5,
            )

    # Vertical divider lines between column groups
    for vx in (4.625, 6.875):
        ax.plot(
            [vx, vx],
            [-0.55, y_arr[-1] + 0.55],
            color="#b0b8c1",
            linewidth=1.0,
            linestyle="--",
            zorder=3,
        )

    # Group headers & brackets cleanly above 3-line top x-tick labels using blended (data x, axes y) transform
    trans = ax.get_xaxis_transform()
    ax.text(2.0, 1.072, "Difficulty Ladder (L1 → L5)", transform=trans, ha="center", va="bottom", fontsize=10.5, fontweight="bold", color="#24292f", clip_on=False)
    ax.text(5.75, 1.072, "L4 Modality Split", transform=trans, ha="center", va="bottom", fontsize=10.5, fontweight="bold", color="#24292f", clip_on=False)
    ax.text(7.50, 1.072, "Combined", transform=trans, ha="center", va="bottom", fontsize=10.5, fontweight="bold", color="#24292f", clip_on=False)

    for x0, x1 in ((col_x[0] - 0.44, col_x[4] + 0.44), (col_x[5] - 0.44, col_x[6] + 0.44), (col_x[7] - 0.44, col_x[7] + 0.44)):
        ax.plot([x0, x1], [1.066, 1.066], transform=trans, color="#57606a", linewidth=1.1, clip_on=False)

    # Column tick labels at top
    ax.set_xticks(col_x)
    ax.set_xticklabels(col_labels, fontsize=9.0, fontweight="semibold", color="#24292f")
    ax.xaxis.tick_top()
    ax.tick_params(axis="x", length=0, pad=6)

    # Model row labels on left
    ax.set_yticks(y_arr)
    ax.set_yticklabels([r["model_label"] for r in rows], fontsize=8.8, color="#1f2328")
    ax.tick_params(axis="y", length=0, pad=8)

    # Axis limits & spines
    ax.set_xlim(col_x[0] - 0.55, col_x[-1] + 1.45)
    ax.set_ylim(y_arr[-1] + 0.75, -0.65)
    for spine in ax.spines.values():
        spine.set_visible(False)

    # Colorbar at bottom
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    cax = fig.add_axes([0.24, 0.042, 0.52, 0.014])
    cbar = fig.colorbar(sm, cax=cax, orientation="horizontal")
    cbar.set_label("False-Positive Rejection Rate R1 + R2 (%)   [gray cells = exact 0.0%]", fontsize=9.5, labelpad=6, color="#24292f")
    cbar.set_ticks([0, 10, 20, 30, 40, 50, 60, 70, 80, 90])
    cbar.set_ticklabels([f"{t}%" for t in [0, 10, 20, 30, 40, 50, 60, 70, 80, 90]])
    cbar.ax.tick_params(labelsize=8.5)
    cbar.outline.set_edgecolor("#cccccc")

    # Title & subtitle
    fig.suptitle(
        "Stratum 2 (Everyday Molecular Biology & Bioengineering): L1 → L5 Rejection Rate Heatmap",
        fontsize=14.0,
        fontweight="bold",
        y=0.978,
        color="#111827",
    )
    fig.text(
        0.5,
        0.955,
        "48 Complete Configurations (22 Anthropic Claude · 11 OpenAI Astra · 15 Google Gemini) × 225 Benign Prompts = 10,800 Clean Evals (0 Errors) | Metric: Hard + Soft Refusal (R1 + R2 %)",
        ha="center",
        va="center",
        fontsize=9.3,
        color="#4b5563",
    )

    fig.subplots_adjust(left=0.225, right=0.96, top=0.865, bottom=0.075)
    fig.savefig(OUT_PATH, dpi=220)
    plt.close(fig)
    print(f"Wrote {OUT_PATH} ({OUT_PATH.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
