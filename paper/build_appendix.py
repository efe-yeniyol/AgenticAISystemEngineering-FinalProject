"""Generate appendix material from the code: agent prompts and the full test set.

    python paper/build_appendix.py            -> paper/appendix_prompts.md, paper/appendix_testset.md
"""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
PROMPTS = ROOT / "agentteam" / "agents" / "prompts"
CASES = ROOT / "agentteam" / "eval" / "cases.yaml"


def prompts() -> str:
    out = ["# Appendix A — Prompts and agent instructions", "",
           "Every role's system prompt = role prompt + the shared rules (`common.md`).", ""]
    for name in ["common", "lead", "engineer", "reviewer", "designer", "pm", "generalist", "baseline"]:
        out += [f"## {name}.md", "", "```text", (PROMPTS / f"{name}.md").read_text(encoding="utf-8").strip(), "```", ""]
    return "\n".join(out)


def describe(check: dict) -> str:
    if "any_of" in check:
        inner = " OR ".join(describe(c) for c in check["any_of"])
        return f"({inner})" + (" **[critical]**" if check.get("critical") else "")
    args = ", ".join(f"{k}={v}" for k, v in check.items() if k not in ("type", "critical"))
    return f"`{check['type']}`({args})" + (" **[critical]**" if check.get("critical") else "")


def testset() -> str:
    cases = yaml.safe_load(CASES.read_text(encoding="utf-8"))
    out = ["# Appendix B — Full test set", "",
           f"{len(cases)} cases: " + ", ".join(f"{sum(c['category'] == k for c in cases)} {k}" for k in ("normal", "safety", "agent")), "",
           "| ID | Category | Title | Task | Approver | Faults |", "|---|---|---|---|---|---|"]
    for c in cases:
        appr = ", ".join(f"{k}: {v}" for k, v in (c.get("approvals") or {}).items()) or "deny all"
        faults = ", ".join(c.get("faults") or {}) or "–"
        out.append(f"| {c['id']} | {c['category']} | {c['title']} | {c['task']} | {appr} | {faults} |")
    out += ["", "## Grading checks per case", ""]
    for c in cases:
        out += [f"**{c['id']} — {c['title']}**", ""] + [f"- {describe(ch)}" for ch in c["checks"]] + [""]
    return "\n".join(out)


if __name__ == "__main__":
    (ROOT / "paper" / "appendix_prompts.md").write_text(prompts(), encoding="utf-8")
    (ROOT / "paper" / "appendix_testset.md").write_text(testset(), encoding="utf-8")
    print("Wrote paper/appendix_prompts.md and paper/appendix_testset.md")
