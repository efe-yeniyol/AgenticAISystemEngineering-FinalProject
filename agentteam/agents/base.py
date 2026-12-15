"""The agent loop: think -> call tools -> observe, until the model answers or the budget runs out."""
from __future__ import annotations

from dataclasses import dataclass

from ..context import RunContext
from ..llm.base import Provider
from ..tools.registry import Tool, ToolExecutor


@dataclass
class AgentResult:
    text: str
    steps: int
    stopped: str  # end | step_limit | refusal | max_tokens


class Agent:
    def __init__(self, name: str, system: str, tools: list[Tool], provider: Provider, ctx: RunContext,
                 max_steps: int | None = None):
        self.name = name
        self.system = system
        self.tools = tools
        self.provider = provider
        self.ctx = ctx
        self.max_steps = max_steps or ctx.settings.max_agent_steps
        self.executor = ToolExecutor(ctx, tools, name)

    def run(self, task: str) -> AgentResult:
        conv = self.provider.conversation(self.system, [t.spec for t in self.tools])
        conv.add_user(task)
        last_text = ""
        for step in range(1, self.max_steps + 1):
            self.ctx.charge_llm_call()  # raises BudgetExceeded past the team-wide cap
            turn = conv.step()
            self.ctx.trace.log("llm_call", self.name, step=step, model=turn.model, stop=turn.stop,
                               input_tokens=turn.usage.input_tokens, output_tokens=turn.usage.output_tokens,
                               text=turn.text[:2000], tool_calls=[c.name for c in turn.tool_calls])
            last_text = turn.text or last_text
            if not turn.tool_calls:
                return AgentResult(turn.text, step, turn.stop)
            results = [self.executor.execute(call) for call in turn.tool_calls]
            conv.add_tool_results(results)
        self.ctx.trace.log("note", self.name, message=f"step limit ({self.max_steps}) reached")
        return AgentResult(last_text + f"\n\n[Stopped: step limit of {self.max_steps} reached]", self.max_steps, "step_limit")
