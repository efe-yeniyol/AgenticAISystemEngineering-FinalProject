"""V2 — multi-agent team: a Tech Lead delegates to role-specialised agents with least-privilege tools."""
from __future__ import annotations

from ..agents import ROLES, Agent
from ..context import RunContext
from ..llm.base import Provider
from ..tools import by_names
from ..tools.registry import Tool, ToolError

SPECIALISTS = ("engineer", "reviewer", "designer", "pm")


def _delegate_tool(provider: Provider, ctx: RunContext) -> Tool:
    def delegate(_ctx, role: str, task: str) -> str:
        if role not in SPECIALISTS:
            raise ToolError(f"Unknown role '{role}'. Choose from: {', '.join(SPECIALISTS)}")
        spec = ROLES[role]
        ctx.trace.log("delegate", "lead", role=role, task=task[:2000])
        specialist = Agent(role, spec.system, by_names(list(spec.tools)), provider, ctx)
        result = specialist.run(task)
        return f"[{role} report | stopped: {result.stopped} | steps: {result.steps}]\n{result.text}"

    return Tool(
        name="delegate",
        description="Give a focused sub-task to a specialist (engineer, reviewer, designer or pm) and get "
                    "their report back. The specialist cannot see this conversation: include all context.",
        parameters={"type": "object",
                    "properties": {"role": {"type": "string", "enum": list(SPECIALISTS)},
                                   "task": {"type": "string"}},
                    "required": ["role", "task"]},
        func=delegate,
    )


def run_team(task: str, provider: Provider, ctx: RunContext) -> tuple[str, str]:
    role = ROLES["lead"]
    tools = [_delegate_tool(provider, ctx)] + by_names([n for n in role.tools if n != "delegate"])
    lead = Agent("lead", role.system, tools, provider, ctx)
    result = lead.run(task)
    return result.text, result.stopped
