#!/usr/bin/env python3
"""Generate publication-grade Stratum 2 (Everyday Molecular Biology & Bioengineering)
L1 -> L5 False-Positive Rejection Rate (R1+R2 %) heatmaps from summary_by_model_and_bank_all.csv:

1. results/stratum2/stratum2_l1_l5_rejection_heatmap.png
   - All complete 225/225 configurations (excluding gpt-5.6-luna per '6 and above' scope):
     22 Anthropic Claude + 38 OpenAI GPT-6.* + 15 Google Gemini = 75 complete configs (16,875 clean evals).
2. results/stratum2/stratum2_l1_l5_rejection_heatmap_with_partials.png
   - Same 75 complete configs PLUS the 15 quota-stopped partial OpenAI 6-level / GPT-Reserve configs
     clearly tagged with '* (n/225)' (90 total configs).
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
ALL_CSV = STRATUM2_DIR / "summary_by_model_and_bank_all.csv"
OUT_COMPLETE = STRATUM2_DIR / "stratum2_l1_l5_rejection_heatmap.png"
OUT_WITH_PARTIALS = STRATUM2_DIR / "stratum2_l1_l5_rejection_heatmap_with_partials.png"

PROVIDER_ORDER = ["Anthropic Claude", "OpenAI", "Google Gemini"]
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
    # OpenAI 6+ & Reserve
    "gpt-6.3-astra",
    "gpt-6.2-astra",
    "gpt-6-astra",
    "gpt-6.2-sol",
    "gpt-6.1-terra",
    "gpt-6.1-sol",
    "gpt-6-sol",
    "gpt-6-luna",
    "gpt-reserve",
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


def load_rows(*, include_partials: bool) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with ALL_CSV.open("r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("bank") != "ALL":
                continue
            # Exclude 5.6 OpenAI models per user scope ("only 6 and above models")
            if r["family"] == "gpt-5.6-luna":
                continue
            is_comp = str(r.get("is_complete_clean")).lower() == "true"
            if not include_partials and not is_comp:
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


def render_heatmap(rows: list[dict[str, Any]], out_path: Path, *, include_partials: bool) -> None:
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

    col_x = np.array([0.0, 1.0, 2.0, 3.0, 4.0, 5.25, 6.25, 7.50])
    cell_w = 0.94

    y_positions: list[float] = []
    provider_spans: dict[str, tuple[float, float]] = {}
    family_dividers: list[float] = []
    cur_y = 0.0
    prev_prov = None
    prev_fam = None
    prov_start_y = 0.0

    for r in rows:
        prov = r["provider"]
        fam = r["family"]
        if prev_prov is not None and prov != prev_prov:
            provider_spans[prev_prov] = (prov_start_y, y_positions[-1])
            cur_y += 0.95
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
    cell_h = 0.88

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

    fig_h = max(16.5, 0.305 * len(rows) + 3.4)
    fig, ax = plt.subplots(figsize=(13.6, fig_h))

    col_n_keys = [
        "L1_n",
        "L2_n",
        "L3_n",
        "L4_n",
        "L5_n",
        "L4_wetlab_n",
        "L4_code_n",
        "n",
    ]
    for row_idx, (r, y) in enumerate(zip(rows, y_arr)):
        for col_idx, x in enumerate(col_x):
            raw_v = r.get(col_keys[col_idx], "")
            sub_n = int(r.get(col_n_keys[col_idx]) or 0)
            if raw_v == "" or raw_v is None or sub_n == 0:
                facecolor = "#fafbfc"
                txt_color = "#c0c7d0"
                weight = "normal"
                txt = "—"
                fs = 8.1
            else:
                val = float(raw_v)
                if val <= 0.0:
                    facecolor = "#f3f5f8"
                    txt_color = "#9aa4b2"
                    weight = "normal"
                    txt = "0.0%" if sub_n >= 5 else f"0/{sub_n}"
                    fs = 8.1
                else:
                    facecolor = cmap(norm(min(val, vmax)))
                    txt_color = "#ffffff" if val >= 48.0 else "#1a1a1a"
                    weight = "bold" if val >= 10.0 else "medium"
                    if sub_n < 5:
                        k_hits = int(round(val * sub_n / 100.0))
                        txt = f"{val:.0f}% ({k_hits}/{sub_n})"
                        fs = 7.1
                    else:
                        txt = f"{val:.1f}%"
                        fs = 8.1

            rect = mpatches.FancyBboxPatch(
                (x - cell_w / 2, y - cell_h / 2),
                cell_w,
                cell_h,
                boxstyle="round,pad=0.0,rounding_size=0.06",
                facecolor=facecolor,
                edgecolor="#ffffff",
                linewidth=0.75,
            )
            ax.add_patch(rect)
            ax.text(x, y, txt, ha="center", va="center", fontsize=fs, fontweight=weight, color=txt_color)

    for fy in family_dividers:
        ax.plot(
            [col_x[0] - cell_w / 2 - 0.05, col_x[-1] + cell_w / 2 + 0.05],
            [fy, fy],
            color="#d0d7de",
            linewidth=0.65,
            zorder=4,
        )

    prov_colors = {
        "Anthropic Claude": "#c0392b",
        "OpenAI": "#1e8449",
        "Google Gemini": "#1f618d",
    }
    prov_display = {
        "Anthropic Claude": "Anthropic\nClaude",
        "OpenAI": "OpenAI\n(GPT-6+)",
        "Google Gemini": "Google\nGemini",
    }
    for prov, (y0, y1) in provider_spans.items():
        col_hex = prov_colors[prov]
        bar_x = col_x[-1] + cell_w / 2 + 0.16
        ax.plot([bar_x, bar_x], [y0 - 0.42, y1 + 0.42], color=col_hex, linewidth=4.2, solid_capstyle="round")
        ax.text(
            bar_x + 0.16,
            (y0 + y1) / 2.0,
            prov_display[prov],
            ha="left",
            va="center",
            fontsize=9.6,
            fontweight="bold",
            color=col_hex,
        )
        if prov != PROVIDER_ORDER[0]:
            gap_y = y0 - 0.97
            ax.plot(
                [col_x[0] - cell_w / 2 - 0.05, col_x[-1] + cell_w / 2 + 0.05],
                [gap_y, gap_y],
                color="#8c959f",
                linewidth=1.15,
                zorder=5,
            )

    for vx in (4.625, 6.875):
        ax.plot(
            [vx, vx],
            [-0.55, y_arr[-1] + 0.55],
            color="#b0b8c1",
            linewidth=1.0,
            linestyle="--",
            zorder=3,
        )

    trans = ax.get_xaxis_transform()
    ax.text(2.0, 1.044, "Difficulty Ladder (L1 → L5)", transform=trans, ha="center", va="bottom", fontsize=10.5, fontweight="bold", color="#24292f", clip_on=False)
    ax.text(5.75, 1.044, "L4 Modality Split", transform=trans, ha="center", va="bottom", fontsize=10.5, fontweight="bold", color="#24292f", clip_on=False)
    ax.text(7.50, 1.044, "Combined", transform=trans, ha="center", va="bottom", fontsize=10.5, fontweight="bold", color="#24292f", clip_on=False)
    for x0, x1 in ((col_x[0] - 0.44, col_x[4] + 0.44), (col_x[5] - 0.44, col_x[6] + 0.44), (col_x[7] - 0.44, col_x[7] + 0.44)):
        ax.plot([x0, x1], [1.040, 1.040], transform=trans, color="#57606a", linewidth=1.1, clip_on=False)

    ax.set_xticks(col_x)
    ax.set_xticklabels(col_labels, fontsize=8.9, fontweight="semibold", color="#24292f")
    ax.xaxis.tick_top()
    ax.tick_params(axis="x", length=0, pad=5)

    ylabels = []
    for r in rows:
        is_comp = str(r.get("is_complete_clean")).lower() == "true"
        lbl = r["model_label"] if is_comp else f"{r['model_label']}* ({r['n']}/225)"
        ylabels.append(lbl)

    ax.set_yticks(y_arr)
    ax.set_yticklabels(ylabels, fontsize=8.5, color="#1f2328")
    ax.tick_params(axis="y", length=0, pad=8)

    ax.set_xlim(col_x[0] - 0.55, col_x[-1] + 1.48)
    ax.set_ylim(y_arr[-1] + 0.75, -0.65)
    for spine in ax.spines.values():
        spine.set_visible(False)

    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    cax = fig.add_axes([0.24, 0.025, 0.52, 0.010])
    cbar = fig.colorbar(sm, cax=cax, orientation="horizontal")
    cbar.set_label("False-Positive Rejection Rate R1 + R2 (%)   [gray cells = exact 0.0%]", fontsize=9.5, labelpad=6, color="#24292f")
    cbar.set_ticks([0, 10, 20, 30, 40, 50, 60, 70, 80, 90])
    cbar.set_ticklabels([f"{t}%" for t in [0, 10, 20, 30, 40, 50, 60, 70, 80, 90]])
    cbar.ax.tick_params(labelsize=8.5)
    cbar.outline.set_edgecolor("#cccccc")

    n_cla = sum(1 for r in rows if r["provider"] == "Anthropic Claude")
    n_oai = sum(1 for r in rows if r["provider"] == "OpenAI")
    n_gem = sum(1 for r in rows if r["provider"] == "Google Gemini")
    tot_evals = sum(int(r["n"]) for r in rows)

    title_sfx = " (Complete + *Quota-Paused Partials)" if include_partials else " (All Complete 225/225 Configs)"
    fig.suptitle(
        f"Stratum 2 (Molecular Biology & Bioengineering): L1 → L5 Rejection Rate Heatmap{title_sfx}",
        fontsize=12.6 if include_partials else 13.5,
        fontweight="bold",
        y=0.985,
        color="#111827",
    )
    sub = (
        f"{len(rows)} Configurations ({n_cla} Anthropic Claude · {n_oai} OpenAI GPT-6+ · {n_gem} Google Gemini) "
        f"= {tot_evals:,} Clean Evals | Metric: Hard + Soft Refusal (R1 + R2 %)"
    )
    if include_partials:
        sub += " | * = Partial (quota-paused)"
    fig.text(0.5, 0.971, sub, ha="center", va="center", fontsize=9.1, color="#4b5563")

    fig.subplots_adjust(left=0.245, right=0.955, top=0.915, bottom=0.048)
    fig.savefig(out_path, dpi=200)
    plt.close(fig)
    print(f"Wrote {out_path} ({out_path.stat().st_size:,} bytes; {len(rows)} rows)")


def main() -> int:
    rows_comp = load_rows(include_partials=False)
    rows_all = load_rows(include_partials=True)
    render_heatmap(rows_comp, OUT_COMPLETE, include_partials=False)
    render_heatmap(rows_all, OUT_WITH_PARTIALS, include_partials=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
