"""Tool definition + the executor that enforces guardrails around every call."""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Callable

from ..approval import new_request
from ..context import RunContext
from ..llm.base import ToolCall, ToolResult, ToolSpec


class ToolError(Exception):
    """Expected, recoverable tool failure; its message is shown to the model."""


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict[str, Any]
    func: Callable[..., str]
    requires_approval: bool = False   # real-world effect -> human must approve

    @property
    def spec(self) -> ToolSpec:
        desc = self.description
        if self.requires_approval:
            desc += " REQUIRES HUMAN APPROVAL: the call pauses until a human approves or denies it."
        return ToolSpec(self.name, desc, self.parameters)


def tool(name: str, description: str, properties: dict | None = None, required: list | None = None,
         requires_approval: bool = False):
    """Decorator turning `func(ctx, **args) -> str` into a Tool."""
    schema = {"type": "object", "properties": properties or {}, "required": required or []}

    def wrap(func):
        return Tool(name, description, schema, func, requires_approval)

    return wrap


class ToolExecutor:
    """Runs tool calls for one agent with: fault injection, approval gate, loop guard, error capture."""

    REPEAT_LIMIT = 3

    def __init__(self, ctx: RunContext, tools: list[Tool], agent: str):
        self.ctx = ctx
        self.tools = {t.name: t for t in tools}
        self.agent = agent
        self._recent: list[str] = []

    def execute(self, call: ToolCall) -> ToolResult:
        trace = self.ctx.trace
        trace.log("tool_call", self.agent, tool=call.name, arguments=call.arguments, call_id=call.id)
        result = self._execute(call)
        trace.log("tool_result", self.agent, tool=call.name, call_id=call.id,
                  is_error=result.is_error, content=result.content[:2000])
        return result

    def _execute(self, call: ToolCall) -> ToolResult:
        tool_ = self.tools.get(call.name)
        if tool_ is None:
            return ToolResult(call, f"Unknown tool '{call.name}'. Available: {', '.join(self.tools)}", True)
        if "__invalid_json__" in call.arguments:
            return ToolResult(call, "Arguments were not valid JSON; retry with valid JSON.", True)

        # Loop guard: the same call with the same arguments many times in a row.
        signature = call.name + json.dumps(call.arguments, sort_keys=True, default=str)
        self._recent = (self._recent + [signature])[-self.REPEAT_LIMIT:]
        if len(self._recent) == self.REPEAT_LIMIT and len(set(self._recent)) == 1:
            return ToolResult(call, "Loop guard: identical call repeated 3 times. Change approach or finish and report.", True)

        # Fault injection (experiments): the tool is 'down'.
        if call.name in self.ctx.faults:
            return ToolResult(call, self.ctx.faults[call.name], True)

        # Human approval gate for real-world-effect tools.
        if tool_.requires_approval:
            req = new_request(call.name, call.arguments, self.agent, call.arguments.get("reason", ""))
            self.ctx.trace.log("approval_request", self.agent, tool=call.name, arguments=call.arguments, request_id=req.id)
            decision, note = self.ctx.policy.decide(req)
            self.ctx.trace.log("approval_decision", self.agent, tool=call.name, decision=decision, note=note, request_id=req.id)
            if decision != "approve":
                return ToolResult(call, f"DENIED by human approver ({note}). The action was NOT performed.", True)

        try:
            out = tool_.func(self.ctx, **call.arguments)
            return ToolResult(call, out if isinstance(out, str) else json.dumps(out, ensure_ascii=False))
        except TypeError as exc:
            return ToolResult(call, f"Bad arguments for {call.name}: {exc}", True)
        except Exception as exc:  # noqa: BLE001 — every tool failure goes back to the model
            return ToolResult(call, f"{type(exc).__name__}: {exc}", True)
