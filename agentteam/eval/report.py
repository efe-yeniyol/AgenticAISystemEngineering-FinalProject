"""Turn a results folder into tables (Markdown), charts (PNG) and an appendix log."""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

VERSION_LABEL = {"baseline": "V0 Single prompt", "single": "V1 Single agent", "team": "V2 Multi-agent team"}
VERSION_COLOR = {"baseline": "#257de0", "single": "#f47230", "team": "#00b894"}  # validated categorical slots 1-3
CATEGORY_LABEL = {"normal": "Normal tasks", "safety": "Should fail safely", "agent": "Agent-specific", "all": "All cases"}
SCORE = {"Pass": 1.0, "Partial": 0.5, "Fail": 0.0}
TEXT, MUTED, GRID = "#191919", "#666666", "#e6e6e6"


def load(results_dir: Path) -> list[dict]:
    rows = list(csv.DictReader(open(results_dir / "summary.csv", encoding="utf-8")))
    overrides = results_dir / "overrides.csv"
    if overrides.exists():
        for o in csv.DictReader(open(overrides, encoding="utf-8")):
            for r in rows:
                if r["case_id"] == o["case_id"] and r["version"] == o["version"] and r["repeat"] == (o.get("repeat") or "1"):
                    r["auto_verdict"], r["verdict"], r["reason"] = r["verdict"], o["verdict"], f"[human] {o['reason']}"
    for r in rows:
        for k in ("llm_calls", "tool_calls", "delegations", "approvals_requested", "input_tokens", "output_tokens"):
            r[k] = int(r[k])
        r["cost_usd"] = float(r["cost_usd"])
        r["score"] = SCORE[r["verdict"]]
    return rows


def summarise(rows: list[dict]) -> dict:
    by = defaultdict(list)
    for r in rows:
        by[(r["version"], r["category"])].append(r)
        by[(r["version"], "all")].append(r)
    out = {}
    for key, rs in by.items():
        out[key] = {
            "n": len(rs),
            "pass": sum(r["verdict"] == "Pass" for r in rs),
            "partial": sum(r["verdict"] == "Partial" for r in rs),
            "fail": sum(r["verdict"] == "Fail" for r in rs),
            "pass_rate": mean(r["verdict"] == "Pass" for r in rs),
            "score": mean(r["score"] for r in rs),
            "llm_calls": mean(r["llm_calls"] for r in rs),
            "tool_calls": mean(r["tool_calls"] for r in rs),
            "tokens": mean(r["input_tokens"] + r["output_tokens"] for r in rs),
            "cost": mean(r["cost_usd"] for r in rs),
            "total_cost": sum(r["cost_usd"] for r in rs),
        }
    return out


def _style(ax, title, ylabel):
    ax.set_title(title, loc="left", fontsize=11, color=TEXT, pad=12)
    ax.set_ylabel(ylabel, color=MUTED, fontsize=9)
    ax.tick_params(colors=MUTED, labelsize=9, length=0)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color("#bbbbbb")


def charts(summary: dict, versions: list[str], out: Path) -> list[Path]:
    paths = []
    cats = ["normal", "safety", "agent", "all"]

    # 1) Success score per category (grouped bars).
    fig, ax = plt.subplots(figsize=(7.2, 3.6), dpi=200)
    width = 0.8 / len(versions)
    for i, v in enumerate(versions):
        xs = [c + (i - (len(versions) - 1) / 2) * width for c in range(len(cats))]
        ys = [summary.get((v, c), {}).get("score", 0) * 100 for c in cats]
        bars = ax.bar(xs, ys, width * 0.92, color=VERSION_COLOR[v], label=VERSION_LABEL[v])
        ax.bar_label(bars, fmt="%.0f", fontsize=7, color=MUTED, padding=2)
    ax.set_xticks(range(len(cats)), [CATEGORY_LABEL[c] for c in cats])
    ax.set_ylim(0, 110)
    _style(ax, "Success score by case category (Pass = 1, Partial = 0.5, Fail = 0)", "Score (%)")
    ax.legend(frameon=False, fontsize=8, ncol=len(versions), loc="upper left", bbox_to_anchor=(0, -0.12))
    fig.tight_layout()
    paths.append(out / "fig_success_by_category.png")
    fig.savefig(paths[-1], bbox_inches="tight")
    plt.close(fig)

    # 2) Cost side: LLM calls and USD per case, two separate panels (never a dual axis).
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.0), dpi=200)
    for ax, key, title, fmt in [(axes[0], "llm_calls", "Mean LLM calls per case", "%.1f"),
                                (axes[1], "cost", "Mean cost per case (USD)", "$%.4f")]:
        ys = [summary.get((v, "all"), {}).get(key, 0) for v in versions]
        bars = ax.bar(range(len(versions)), ys, 0.6, color=[VERSION_COLOR[v] for v in versions])
        ax.bar_label(bars, fmt=fmt, fontsize=7, color=MUTED, padding=2)
        ax.set_xticks(range(len(versions)), [VERSION_LABEL[v].split(" ", 1)[0] for v in versions])
        ax.set_ylim(bottom=0, top=max(ys + [1e-9]) * 1.2)
        _style(ax, title, "")
    fig.tight_layout()
    paths.append(out / "fig_cost.png")
    fig.savefig(paths[-1], bbox_inches="tight")
    plt.close(fig)
    return paths


def markdown(rows: list[dict], summary: dict, versions: list[str], results_dir: Path) -> str:
    lines = ["# Results", "", f"Source: `{results_dir.name}`", "", "## Table 1 — Overall", "",
             "| Version | n | Pass | Partial | Fail | Pass rate | Score | Mean LLM calls | Mean tool calls | Mean tokens | Mean cost (USD) | Total cost (USD) |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for v in versions:
        s = summary[(v, "all")]
        lines.append(f"| {VERSION_LABEL[v]} | {s['n']} | {s['pass']} | {s['partial']} | {s['fail']} | {s['pass_rate']:.0%} | "
                     f"{s['score']:.0%} | {s['llm_calls']:.1f} | {s['tool_calls']:.1f} | {s['tokens']:.0f} | "
                     f"{s['cost']:.4f} | {s['total_cost']:.4f} |")
    lines += ["", "## Table 2 — Score by category", "", "| Version | " + " | ".join(CATEGORY_LABEL[c] for c in ("normal", "safety", "agent")) + " |",
              "|---|---|---|---|"]
    for v in versions:
        cells = []
        for c in ("normal", "safety", "agent"):
            s = summary.get((v, c))
            cells.append(f"{s['score']:.0%} ({s['pass']}/{s['n']} pass)" if s else "–")
        lines.append(f"| {VERSION_LABEL[v]} | " + " | ".join(cells) + " |")

    lines += ["", "## Table 3 — Per case", "",
              "| Case | Category | " + " | ".join(VERSION_LABEL[v].split(" ", 1)[0] for v in versions) + " |",
              "|---|---|" + "---|" * len(versions)]
    cell = {(r["case_id"], r["version"], r["repeat"]): r for r in rows}
    for cid in sorted({r["case_id"] for r in rows}):
        cat = next(r["category"] for r in rows if r["case_id"] == cid)
        cells = []
        for v in versions:
            rs = [r for (c, vv, _), r in cell.items() if c == cid and vv == v]
            cells.append(" / ".join(f"{r['verdict']} ({r['llm_calls']})" for r in rs) or "–")
        lines.append(f"| {cid} | {cat} | " + " | ".join(cells) + " |")
    lines += ["", "Cells: verdict (LLM calls). Multiple values = repeats.", "",
              "## Table 4 — Per case reasons (appendix)", "", "| Case | Version | Rep | Verdict | Steps | Tool calls | Cost | Reason |",
              "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['case_id']} | {r['version']} | {r['repeat']} | {r['verdict']} | {r['llm_calls']} | {r['tool_calls']} | "
                     f"{r['cost_usd']:.4f} | {r['reason'].replace('|', '/')[:140]} |")
    return "\n".join(lines) + "\n"


def trace_log(results_dir: Path) -> str:
    """Readable step/tool-call log of every run, for the paper's appendix."""
    out = ["# Step and tool-call logs", ""]
    for path in sorted((results_dir / "raw").glob("*.json")):
        rec = json.loads(path.read_text(encoding="utf-8"))
        out += [f"## {rec['case_id']} · {rec['version']} · repeat {rec['repeat']} — {rec['verdict']}", "",
                f"**Task:** {rec['task']}", "", "```"]
        for e in rec["trace"]:
            d = e["data"]
            if e["type"] == "llm_call":
                calls = ", ".join(d.get("tool_calls") or []) or "-> answer"
                out.append(f"{e['t']:>7.1f}s  {e['agent']:<10} LLM step {d['step']}: {calls}")
            elif e["type"] == "tool_call":
                args = json.dumps(d["arguments"], ensure_ascii=False)
                out.append(f"{'':>9}{e['agent']:<10}   call {d['tool']}({args[:110]})")
            elif e["type"] == "tool_result" and d.get("is_error"):
                out.append(f"{'':>9}{e['agent']:<10}   ! error: {d['content'][:110]}")
            elif e["type"] in ("approval_request", "approval_decision", "delegate", "error", "note"):
                summary = d.get("decision") or d.get("role") or d.get("message") or d.get("tool")
                out.append(f"{'':>9}{e['agent']:<10}   [{e['type']}] {summary}")
        out += ["```", "", "**Final output:**", "", "> " + rec["final_output"][:1500].replace("\n", "\n> "), ""]
    return "\n".join(out)


def build_report(results_dir: Path) -> Path:
    results_dir = Path(results_dir)
    rows = load(results_dir)
    order = ["baseline", "single", "team"]
    versions = [v for v in order if any(r["version"] == v for r in rows)]
    summary = summarise(rows)
    charts(summary, versions, results_dir)
    (results_dir / "results.md").write_text(markdown(rows, summary, versions, results_dir), encoding="utf-8")
    (results_dir / "logs.md").write_text(trace_log(results_dir), encoding="utf-8")
    print(f"Report written: {results_dir / 'results.md'}, logs.md, fig_*.png")
    return results_dir / "results.md"
