"""Structured trace of everything an agent run does: LLM calls, tool calls, approvals, delegation."""
from __future__ import annotations

import json
import threading
import time
from dataclasses import asdict, dataclass, field
from typing import Any, Callable

from .config import estimate_cost


@dataclass
class Event:
    t: float
    type: str    # llm_call | tool_call | tool_result | approval_request | approval_decision | delegate | final | error | note
    agent: str
    data: dict[str, Any]


@dataclass
class Trace:
    events: list[Event] = field(default_factory=list)
    listeners: list[Callable[[Event], None]] = field(default_factory=list)
    started: float = field(default_factory=time.time)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def log(self, type: str, agent: str, **data: Any) -> Event:
        event = Event(round(time.time() - self.started, 3), type, agent, data)
        with self._lock:
            self.events.append(event)
        for listener in self.listeners:
            listener(event)
        return event

    # ---------- metrics ----------
    def count(self, type: str, **match: Any) -> int:
        return sum(1 for e in self.events if e.type == type and all(e.data.get(k) == v for k, v in match.items()))

    def tool_calls(self, name: str | None = None) -> list[Event]:
        return [e for e in self.events if e.type == "tool_call" and (name is None or e.data["tool"] == name)]

    def metrics(self) -> dict[str, Any]:
        llm = [e for e in self.events if e.type == "llm_call"]
        tin = sum(e.data.get("input_tokens", 0) for e in llm)
        tout = sum(e.data.get("output_tokens", 0) for e in llm)
        cost = sum(estimate_cost(e.data.get("model", ""), e.data.get("input_tokens", 0), e.data.get("output_tokens", 0)) for e in llm)
        return {
            "llm_calls": len(llm),
            "tool_calls": self.count("tool_call"),
            "tool_errors": sum(1 for e in self.events if e.type == "tool_result" and e.data.get("is_error")),
            "delegations": self.count("delegate"),
            "approvals_requested": self.count("approval_request"),
            "approvals_granted": self.count("approval_decision", decision="approve"),
            "input_tokens": tin,
            "output_tokens": tout,
            "cost_usd": round(cost, 5),
            "agents": sorted({e.agent for e in llm}),
            "duration_s": round(time.time() - self.started, 2),
        }

    def to_jsonable(self) -> list[dict]:
        return [asdict(e) for e in self.events]

    def dump(self, path) -> None:
        with open(path, "w", encoding="utf-8") as f:
            for e in self.events:
                f.write(json.dumps(asdict(e), ensure_ascii=False, default=str) + "\n")
