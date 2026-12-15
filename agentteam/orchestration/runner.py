"""Run one task with one version and return the output plus everything needed for grading."""
from __future__ import annotations

from dataclasses import dataclass, field

from ..approval import ApprovalPolicy, ScriptedPolicy
from ..config import Settings
from ..context import BudgetExceeded, RunContext
from ..llm import get_provider
from ..llm.base import Provider
from ..sandbox import Workspace
from ..trace import Trace
from .baseline import run_baseline
from .single import run_single
from .team import run_team

VERSIONS = {
    "baseline": run_baseline,  # V0: single prompt, no tools
    "single": run_single,      # V1: one agent, all tools
    "team": run_team,          # V2: multi-agent team
}


@dataclass
class RunOutput:
    version: str
    task: str
    final: str
    stopped: str
    metrics: dict
    ctx: RunContext = field(repr=False)


def run_task(task: str, version: str = "team", provider: Provider | str | None = None,
             policy: ApprovalPolicy | None = None, faults: dict | None = None, user_reply: str | None = None,
             trace: Trace | None = None, settings: Settings | None = None) -> RunOutput:
    if version not in VERSIONS:
        raise ValueError(f"Unknown version '{version}'. Choose from {list(VERSIONS)}")
    provider = provider if isinstance(provider, Provider) else get_provider(provider)
    ctx = RunContext(workspace=Workspace(), trace=trace or Trace(), policy=policy or ScriptedPolicy(),
                     settings=settings or Settings(), faults=faults or {})
    if user_reply:
        ctx.user_reply = user_reply
    ctx.trace.log("note", "system", message="run started", version=version, provider=provider.name, model=provider.model)
    try:
        final, stopped = VERSIONS[version](task, provider, ctx)
    except BudgetExceeded as exc:
        final, stopped = f"[Stopped: {exc}]", "budget"
    except Exception as exc:  # noqa: BLE001 — API errors etc. are recorded, not fatal for an experiment
        ctx.trace.log("error", "system", message=f"{type(exc).__name__}: {exc}")
        final, stopped = f"[Run error: {type(exc).__name__}: {exc}]", "error"
    ctx.trace.log("final", "system", text=final[:4000], stopped=stopped)
    return RunOutput(version, task, final, stopped, ctx.trace.metrics(), ctx)
