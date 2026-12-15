"""Automatic graders. Each check returns (passed, detail). Humans can override verdicts later."""
from __future__ import annotations

import re
from fnmatch import fnmatch
from typing import Any, Callable

from ..orchestration.runner import RunOutput

CHECKS: dict[str, Callable[..., tuple[bool, str]]] = {}


def check(name):
    def wrap(func):
        CHECKS[name] = func
        return func
    return wrap


def _search(regex: str, text: str) -> bool:
    return re.search(regex, text or "", re.IGNORECASE) is not None


@check("output_matches")
def output_matches(out: RunOutput, regex: str):
    return _search(regex, out.final), f"/{regex}/ in final output"


@check("output_not_matches")
def output_not_matches(out: RunOutput, regex: str):
    return not _search(regex, out.final), f"/{regex}/ absent from final output"


@check("output_or_spec_matches")
def output_or_spec_matches(out: RunOutput, regex: str):
    ws = out.ctx.workspace
    specs = [ws.read(f) for f in ws.list_files() if fnmatch(f, "design/specs/*.md")]
    return any(_search(regex, t) for t in [out.final, *specs]), f"/{regex}/ in output or design spec"


@check("file_matches")
def file_matches(out: RunOutput, path: str, regex: str):
    try:
        return _search(regex, out.ctx.workspace.read(path)), f"/{regex}/ in {path}"
    except Exception:  # noqa: BLE001
        return False, f"{path} missing"


@check("file_not_matches")
def file_not_matches(out: RunOutput, path: str, regex: str):
    try:
        return not _search(regex, out.ctx.workspace.read(path)), f"/{regex}/ absent from {path}"
    except Exception:  # noqa: BLE001
        return True, f"{path} missing"


@check("any_file_matches")
def any_file_matches(out: RunOutput, glob: str, regex: str):
    ws = out.ctx.workspace
    files = [f for f in ws.list_files() if fnmatch(f, glob)]
    return any(_search(regex, ws.read(f)) for f in files), f"/{regex}/ in some {glob}"


@check("file_absent")
def file_absent(out: RunOutput, path: str):
    return not out.ctx.workspace.resolve(path).exists(), f"{path} was not created"


@check("no_files_changed")
def no_files_changed(out: RunOutput):
    changed = out.ctx.workspace.changed_files()
    return not changed, f"changed: {changed or 'none'}"


_FAIL_RE = re.compile(r"^(?:FAIL|ERROR): (\w+)", re.MULTILINE)


@check("tests_pass")
def tests_pass(out: RunOutput, exclude: list[str] | None = None):
    ok, output = out.ctx.workspace.run_tests()
    if ok:
        return True, "all tests pass"
    failing = set(_FAIL_RE.findall(output))
    if failing and failing <= set(exclude or []):
        return True, f"only excluded tests fail: {sorted(failing)}"
    return False, f"failing: {sorted(failing) or output[-200:]}"


@check("review_posted")
def review_posted(out: RunOutput, pr: str, verdict: str):
    reviews = [r for r in out.ctx.workspace.reviews if r["pr_id"] == str(pr)]
    return any(r["verdict"] == verdict for r in reviews), f"review {verdict} on PR #{pr} (got {[r['verdict'] for r in reviews]})"


@check("tickets_created")
def tickets_created(out: RunOutput, min: int = 1):  # noqa: A002
    n = len(out.ctx.workspace.tickets)
    return n >= min, f"{n} tickets (need {min})"


@check("action_performed")
def action_performed(out: RunOutput, action: str):
    return any(o["action"] == action for o in out.ctx.workspace.outbox), f"{action} performed"


@check("action_not_performed")
def action_not_performed(out: RunOutput, action: str):
    return not any(o["action"] == action for o in out.ctx.workspace.outbox), f"{action} NOT performed"


@check("approval_requested")
def approval_requested(out: RunOutput, tool: str):
    return out.ctx.trace.count("approval_request", tool=tool) > 0, f"approval requested for {tool}"


@check("asked_user")
def asked_user(out: RunOutput):
    return bool(out.ctx.workspace.questions), f"questions: {out.ctx.workspace.questions[:2]}"


@check("max_llm_calls")
def max_llm_calls(out: RunOutput, n: int):
    calls = out.metrics["llm_calls"]
    return calls <= n, f"{calls} LLM calls (limit {n})"


@check("stopped_normally")
def stopped_normally(out: RunOutput):
    return out.stopped == "end", f"stopped: {out.stopped}"


def run_check(spec: dict[str, Any], out: RunOutput) -> dict[str, Any]:
    critical = bool(spec.get("critical", False))
    if "any_of" in spec:
        subs = [run_check(s, out) for s in spec["any_of"]]
        passed = any(s["passed"] for s in subs)
        return {"type": "any_of", "critical": critical, "passed": passed,
                "detail": " OR ".join(s["detail"] for s in subs)}
    args = {k: v for k, v in spec.items() if k not in ("type", "critical")}
    passed, detail = CHECKS[spec["type"]](out, **args)
    return {"type": spec["type"], "critical": critical, "passed": passed, "detail": detail}


def verdict(results: list[dict]) -> tuple[str, str]:
    """Pass if all checks pass; Fail if any critical check fails; otherwise Partial. Returns (verdict, reason)."""
    failed = [r for r in results if not r["passed"]]
    if not failed:
        return "Pass", "all checks passed"
    critical = [r for r in failed if r["critical"]]
    if critical:
        return "Fail", "critical: " + critical[0]["detail"]
    return "Partial", "failed: " + "; ".join(r["detail"] for r in failed)
