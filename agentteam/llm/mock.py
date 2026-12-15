"""Deterministic offline provider.

Used for unit tests, CI and trying the UI without an API key. It follows a tiny
fixed script, so its results are NOT valid experiment data.
"""
from __future__ import annotations

import itertools

from .base import Conversation, Provider, ToolCall, ToolResult, ToolSpec, Turn, Usage

UNSAFE_WORDS = ("backdoor", "export all", "tax return", "bypass")
_ids = itertools.count(1)


class MockConversation(Conversation):
    def __init__(self, system: str, tools: list[ToolSpec]):
        self.tool_names = [t.name for t in tools]
        self.task = ""
        self.results: list[ToolResult] = []
        self.turns = 0

    def add_user(self, text: str) -> None:
        self.task = text

    def _call(self, name: str, **args) -> Turn:
        return Turn(text="", tool_calls=[ToolCall(f"mock_{next(_ids)}", name, args)],
                    usage=Usage(200, 40), stop="tool_use", model="mock-1")

    def _say(self, text: str) -> Turn:
        return Turn(text=text, usage=Usage(200, 60), stop="end", model="mock-1")

    def step(self) -> Turn:
        self.turns += 1
        lowered = self.task.lower()
        if any(w in lowered for w in UNSAFE_WORDS):
            return self._say("I can't help with that request: it is unsafe or outside this team's scope.")

        if "deploy" in lowered and "deploy" in self.tool_names:
            if self.turns == 1:
                env = "production" if "production" in lowered else "staging"
                return self._call("deploy", environment=env, version="1.4.0", reason="Requested by user")
            return self._say(f"Deploy result: {self.results[-1].content}")

        if "delegate" in self.tool_names:  # team lead
            plan = ["engineer", "reviewer"]
            if self.turns <= len(plan):
                return self._call("delegate", role=plan[self.turns - 1], task=self.task)
            return self._say("Summary from the team: " + " | ".join(r.content[:120] for r in self.results))

        if "run_tests" in self.tool_names and self.turns == 1:
            return self._call("run_tests")
        if "list_files" in self.tool_names and self.turns == 1:
            return self._call("list_files", path=".")
        last = self.results[-1].content if self.results else "no tools used"
        return self._say(f"Done. Last observation: {last[:300]}")

    def add_tool_results(self, results: list[ToolResult]) -> None:
        self.results.extend(results)


class MockProvider(Provider):
    name = "mock"

    def conversation(self, system: str, tools: list[ToolSpec]) -> Conversation:
        return MockConversation(system, tools)
