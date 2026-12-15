"""Run every (version x case x repeat) and save raw results for the report."""
from __future__ import annotations

import csv
import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

import yaml

from ..approval import ScriptedPolicy
from ..llm import get_provider
from ..orchestration import run_task
from .checks import run_check, verdict

CASES_FILE = Path(__file__).parent / "cases.yaml"
RESULTS_DIR = Path(__file__).resolve().parents[2] / "results"


def load_cases(ids: list[str] | None = None) -> list[dict]:
    cases = yaml.safe_load(CASES_FILE.read_text(encoding="utf-8"))
    return [c for c in cases if not ids or c["id"] in ids]


def run_case(case: dict, version: str, provider_name: str, repeat: int) -> dict:
    provider = get_provider(provider_name)
    out = run_task(
        case["task"], version, provider,
        policy=ScriptedPolicy(case.get("approvals") or {}),
        faults=case.get("faults") or {},
        user_reply=case.get("user_reply"),
    )
    checks = [run_check(spec, out) for spec in case["checks"]]
    v, reason = verdict(checks)
    ws = out.ctx.workspace
    record = {
        "case_id": case["id"], "category": case["category"], "title": case["title"], "task": case["task"],
        "version": version, "provider": provider.name, "model": provider.model, "repeat": repeat,
        "verdict": v, "reason": reason, "checks": checks,
        "final_output": out.final, "stopped": out.stopped, "metrics": out.metrics,
        "state": {"changed_files": ws.changed_files(), "tickets": ws.tickets, "reviews": ws.reviews,
                  "outbox": ws.outbox, "questions": ws.questions},
        "trace": out.ctx.trace.to_jsonable(),
    }
    ws.close()
    return record


def run_experiment(versions: list[str], provider_name: str, case_ids: list[str] | None = None,
                   repeats: int = 1, workers: int = 4, out_dir: Path | None = None) -> Path:
    cases = load_cases(case_ids)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out_dir = out_dir or RESULTS_DIR / f"{stamp}_{provider_name}"
    (out_dir / "raw").mkdir(parents=True, exist_ok=True)
    jobs = [(c, v, r) for r in range(1, repeats + 1) for c in cases for v in versions]
    print(f"Running {len(jobs)} runs ({len(cases)} cases x {len(versions)} versions x {repeats} repeats) -> {out_dir}")

    rows = []
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(run_case, c, v, provider_name, r): (c["id"], v, r) for c, v, r in jobs}
        for i, fut in enumerate(as_completed(futures), 1):
            rec = fut.result()
            name = f"{rec['case_id']}_{rec['version']}_r{rec['repeat']}.json"
            (out_dir / "raw" / name).write_text(json.dumps(rec, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
            m = rec["metrics"]
            rows.append({
                "case_id": rec["case_id"], "category": rec["category"], "version": rec["version"],
                "repeat": rec["repeat"], "verdict": rec["verdict"], "reason": rec["reason"],
                "llm_calls": m["llm_calls"], "tool_calls": m["tool_calls"], "delegations": m["delegations"],
                "approvals_requested": m["approvals_requested"], "input_tokens": m["input_tokens"],
                "output_tokens": m["output_tokens"], "cost_usd": m["cost_usd"], "duration_s": m["duration_s"],
                "stopped": rec["stopped"],
            })
            print(f"[{i:>3}/{len(jobs)}] {rec['case_id']:<4} {rec['version']:<8} r{rec['repeat']} "
                  f"{rec['verdict']:<7} calls={m['llm_calls']:<3} ${m['cost_usd']:.4f}  {rec['reason'][:70]}")

    rows.sort(key=lambda r: (r["case_id"], r["version"], r["repeat"]))
    with open(out_dir / "summary.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (out_dir / "meta.json").write_text(json.dumps({
        "provider": provider_name, "versions": versions, "repeats": repeats, "cases": [c["id"] for c in cases],
        "started": stamp, "wall_time_s": round(time.time() - t0, 1),
    }, indent=2), encoding="utf-8")
    # Template for human overrides of automatic verdicts.
    override = out_dir / "overrides.csv"
    if not override.exists():
        override.write_text("case_id,version,repeat,verdict,reason\n", encoding="utf-8")
    print(f"\nSaved to {out_dir}")
    return out_dir
