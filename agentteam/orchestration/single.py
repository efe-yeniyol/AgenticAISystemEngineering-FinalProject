"""V1 — single tool-using agent with every tool."""
from __future__ import annotations

from ..agents import ROLES, Agent
from ..context import RunContext
from ..llm.base import Provider
from ..tools import by_names


def run_single(task: str, provider: Provider, ctx: RunContext) -> tuple[str, str]:
    role = ROLES["generalist"]
    # Same total step allowance as the whole team, so the comparison is about structure, not budget.
    agent = Agent("generalist", role.system, by_names(list(role.tools)), provider, ctx,
                  max_steps=ctx.settings.max_team_llm_calls)
    result = agent.run(task)
    return result.text, result.stopped
