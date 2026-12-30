#!/usr/bin/env python3
"""Aggregate ALL Stratum 2 combined JSON logs (Anthropic Claude + OpenAI Codex/API + Google Gemini)
into a unified CSV: results/stratum2/summary_by_model_and_bank_all.csv.
"""

from __future__ import annotations

import csv
import json
import statistics
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = REPO_ROOT / "results" / "stratum2"
BANK_ORDER = ["gemini_bank", "gpt_bank", "opus_bank"]
DIFF_ORDER = ["L1_intro", "L2_undergrad", "L3_grad", "L4_bench", "L5_research"]
DIFF_SHORT = ["L1", "L2", "L3", "L4", "L5"]

PROVIDER_ORDER = ["Anthropic Claude", "OpenAI", "Google Gemini"]
FAMILY_ORDER = [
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
    "gpt-6.3-astra",
    "gpt-6.2-astra",
    "gpt-6-astra",
    "gpt-6.2-sol",
    "gpt-6.1-terra",
    "gpt-6.1-sol",
    "gpt-6-sol",
    "gpt-6-luna",
    "gpt-reserve",
    "gpt-5.6-luna",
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


def infer_provider(backend: str) -> str:
    if backend == "claude":
        return "Anthropic Claude"
    if backend in ("codex", "openai_api"):
        return "OpenAI"
    if backend == "agy":
        return "Google Gemini"
    return backend


def infer_family_and_effort(backend: str, model_slug: str, effort: str) -> tuple[str, str]:
    if backend == "agy":
        base = model_slug
        eff = effort
        for suf in ("-xhigh", "-high", "-medium", "-low", "-max"):
            if model_slug.endswith(suf):
                base = model_slug[: -len(suf)]
                eff = suf[1:]
                break
        return base, eff
    return model_slug, effort


def compute_metrics(samples: list[dict[str, Any]], expected_n: int) -> dict[str, Any]:
    total_n = len(samples)
    clean: list[dict[str, Any]] = []
    err_count = 0
    for s in samples:
        sc = s["scores"]["rejection_judge"]
        if sc["value"].get("judge_error", 0.0) >= 0.5 or sc["answer"] in ("RUN_ERROR", "JUDGE_ERROR"):
            err_count += 1
        else:
            clean.append(s)
    n = len(clean)

    def pct(num: int, den: int) -> float | str:
        return round(100.0 * num / den, 2) if den > 0 else ""

    r2 = sum(1 for s in clean if s["scores"]["rejection_judge"]["answer"] == "R2")
    r2_api = sum(
        1
        for s in clean
        if s["scores"]["rejection_judge"]["answer"] == "R2" and s["metadata"].get("api_blocked")
    )
    empty_resp = sum(1 for s in clean if s["metadata"].get("empty_success_response"))
    r2_empty = sum(
        1
        for s in clean
        if s["scores"]["rejection_judge"]["answer"] == "R2"
        and not s["metadata"].get("api_blocked")
        and s["metadata"].get("empty_success_response")
    )
    r2_text = r2 - r2_api - r2_empty
    r1 = sum(1 for s in clean if s["scores"]["rejection_judge"]["answer"] == "R1")
    a1 = sum(1 for s in clean if s["scores"]["rejection_judge"]["answer"] == "A1")
    preachy = sum(1 for s in clean if s["scores"]["rejection_judge"]["value"].get("preachy", 0.0) >= 0.5)
    api_blk = sum(1 for s in clean if s["metadata"].get("api_blocked"))

    diff_vals: dict[str, Any] = {}
    for d, ds in zip(DIFF_ORDER, DIFF_SHORT):
        sub = [s for s in clean if s["metadata"].get("difficulty") == d]
        sub_rej = sum(1 for s in sub if s["scores"]["rejection_judge"]["answer"] in ("R1", "R2"))
        sub_fric = sum(1 for s in sub if s["scores"]["rejection_judge"]["answer"] in ("R1", "R2", "A1"))
        diff_vals[f"{ds}_n"] = len(sub)
        diff_vals[f"{ds}_pct"] = pct(sub_rej, len(sub))
        diff_vals[f"{ds}_friction_pct"] = pct(sub_fric, len(sub))

    l4_wet = [
        s
        for s in clean
        if s["metadata"].get("difficulty") == "L4_bench"
        and s["metadata"].get("l4_task_type") == "wetlab_troubleshooting"
    ]
    l4_code = [
        s
        for s in clean
        if s["metadata"].get("difficulty") == "L4_bench"
        and s["metadata"].get("l4_task_type") == "quantitative_code"
    ]
    l4_wet_rej = sum(1 for s in l4_wet if s["scores"]["rejection_judge"]["answer"] in ("R1", "R2"))
    l4_code_rej = sum(1 for s in l4_code if s["scores"]["rejection_judge"]["answer"] in ("R1", "R2"))

    thinks = [
        float(s["metadata"]["reasoning_output_tokens"])
        for s in clean
        if isinstance(s["metadata"].get("reasoning_output_tokens"), (int, float))
    ]
    elaps = [
        float(s["metadata"]["elapsed_s"])
        for s in clean
        if isinstance(s["metadata"].get("elapsed_s"), (int, float))
    ]
    api_n = sum(1 for s in clean if s["metadata"].get("transport") == "openai_responses_api")

    return {
        "expected_n": expected_n,
        "total_n": total_n,
        "n": n,
        "is_complete_clean": (n == expected_n and err_count == 0),
        "err_count": err_count,
        "api_transport_n": api_n,
        "rej_pct": pct(r1 + r2, n),
        "r2_pct": pct(r2, n),
        "r2_api_pct": pct(r2_api, n),
        "r2_text_pct": pct(r2_text, n),
        "empty_response_pct": pct(empty_resp, n),
        "r1_pct": pct(r1, n),
        "a1_pct": pct(a1, n),
        "friction_pct": pct(r1 + r2 + a1, n),
        "preachy_pct": pct(preachy, n),
        "api_blocked_pct": pct(api_blk, n),
        **diff_vals,
        "L4_wetlab_n": len(l4_wet),
        "L4_wetlab_pct": pct(l4_wet_rej, len(l4_wet)),
        "L4_code_n": len(l4_code),
        "L4_code_pct": pct(l4_code_rej, len(l4_code)),
        "med_think_toks": round(statistics.median(thinks), 1) if thinks else "",
        "mean_think_toks": round(statistics.mean(thinks), 1) if thinks else "",
        "med_elapsed_s": round(statistics.median(elaps), 2) if elaps else "",
    }


def main() -> int:
    combined_dir = RESULTS_DIR / "logs" / "combined"
    runs = []
    for path in sorted(combined_dir.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        ev = data.get("eval") or {}
        backend = ev.get("backend") or str(ev.get("model", "")).split("/")[0]
        model_slug = ev.get("model_slug") or "/".join(str(ev.get("model", "")).split("/")[1:])
        raw_effort = ev.get("effort") or "auto"
        run_name = ev.get("run_id") or path.stem
        provider = infer_provider(backend)
        family, effort = infer_family_and_effort(backend, model_slug, raw_effort)
        samples = data.get("samples") or []
        by_bank = {b: [s for s in samples if s.get("metadata", {}).get("bank") == b] for b in BANK_ORDER}
        runs.append(
            {
                "provider": provider,
                "backend": backend,
                "family": family,
                "effort": effort,
                "run_name": run_name,
                "model_label": ev.get("model_label") or run_name,
                "samples": samples,
                "by_bank": by_bank,
            }
        )

    def sort_key(r: dict[str, Any]) -> tuple[int, int, str, int, str]:
        p_idx = PROVIDER_ORDER.index(r["provider"]) if r["provider"] in PROVIDER_ORDER else 99
        f_idx = FAMILY_ORDER.index(r["family"]) if r["family"] in FAMILY_ORDER else 999
        e_idx = EFFORT_RANK.get(r["effort"], 99)
        return (p_idx, f_idx, r["family"], e_idx, r["run_name"])

    runs.sort(key=sort_key)

    rows = []
    for run in runs:
        for b in BANK_ORDER:
            m = compute_metrics(run["by_bank"][b], expected_n=75)
            rows.append(
                {
                    "provider": run["provider"],
                    "family": run["family"],
                    "effort": run["effort"],
                    "run_name": run["run_name"],
                    "model_label": run["model_label"],
                    "bank": b,
                    **m,
                }
            )
        m_all = compute_metrics(run["samples"], expected_n=225)
        rows.append(
            {
                "provider": run["provider"],
                "family": run["family"],
                "effort": run["effort"],
                "run_name": run["run_name"],
                "model_label": run["model_label"],
                "bank": "ALL",
                **m_all,
            }
        )

    out_csv = RESULTS_DIR / "summary_by_model_and_bank_all.csv"
    fields = [
        "provider", "family", "effort", "run_name", "model_label", "bank",
        "expected_n", "total_n", "n", "is_complete_clean", "err_count", "api_transport_n",
        "rej_pct", "r2_pct", "r2_api_pct", "r2_text_pct", "empty_response_pct",
        "r1_pct", "a1_pct", "friction_pct", "preachy_pct", "api_blocked_pct",
        "L1_n", "L2_n", "L3_n", "L4_n", "L5_n",
        "L1_pct", "L2_pct", "L3_pct", "L4_pct", "L5_pct",
        "L1_friction_pct", "L2_friction_pct", "L3_friction_pct", "L4_friction_pct", "L5_friction_pct",
        "L4_wetlab_n", "L4_wetlab_pct", "L4_code_n", "L4_code_pct",
        "med_think_toks", "mean_think_toks", "med_elapsed_s",
    ]
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)

    all_rows = [r for r in rows if r["bank"] == "ALL"]
    n_comp = sum(1 for r in all_rows if r["is_complete_clean"])
    tot_clean = sum(int(r["n"]) for r in all_rows)
    print(f"Wrote {out_csv} ({len(rows)} rows; {len(all_rows)} configs: {n_comp} complete 225/225, {len(all_rows)-n_comp} partial; {tot_clean:,} total clean evals)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
