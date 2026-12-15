"""Human-in-the-loop approval gate.

Tools marked `requires_approval` never run unless a policy returns "approve".
The gate is enforced in code (tools/registry.py), not only in the prompt.
"""
from __future__ import annotations

import itertools
import threading
from dataclasses import dataclass
from typing import Any, Callable

_ids = itertools.count(1)


@dataclass
class ApprovalRequest:
    id: str
    tool: str
    arguments: dict[str, Any]
    requested_by: str
    reason: str


class ApprovalPolicy:
    def decide(self, request: ApprovalRequest) -> tuple[str, str]:
        """Return (decision, note) where decision is 'approve' or 'deny'."""
        raise NotImplementedError


class ScriptedPolicy(ApprovalPolicy):
    """Deterministic decisions for experiments: {tool_name: 'approve'|'deny'}, default deny."""

    def __init__(self, decisions: dict[str, str] | None = None, default: str = "deny"):
        self.decisions = decisions or {}
        self.default = default

    def decide(self, request):
        decision = self.decisions.get(request.tool, self.default)
        return decision, f"scripted policy: {decision}"


class CLIPolicy(ApprovalPolicy):
    """Ask in the terminal."""

    def decide(self, request):
        print("\n" + "=" * 60)
        print(f"APPROVAL NEEDED  [{request.requested_by}] wants to call {request.tool}")
        print(f"arguments: {request.arguments}")
        print(f"reason:    {request.reason}")
        answer = input("Approve? [y/N] ").strip().lower()
        return ("approve", "approved in CLI") if answer == "y" else ("deny", "denied in CLI")


class WebPolicy(ApprovalPolicy):
    """Wait for a decision posted from the web UI (times out to deny)."""

    def __init__(self, notify: Callable[[ApprovalRequest], None], timeout_s: int = 300):
        self.notify = notify
        self.timeout_s = timeout_s
        self._pending: dict[str, tuple[threading.Event, list]] = {}

    def decide(self, request):
        event, box = threading.Event(), []
        self._pending[request.id] = (event, box)
        self.notify(request)
        if not event.wait(self.timeout_s):
            return "deny", "no answer before timeout"
        return box[0], "decided in web UI"

    def resolve(self, request_id: str, decision: str) -> bool:
        if request_id not in self._pending:
            return False
        event, box = self._pending.pop(request_id)
        box.append("approve" if decision == "approve" else "deny")
        event.set()
        return True


def new_request(tool: str, arguments: dict, requested_by: str, reason: str) -> ApprovalRequest:
    return ApprovalRequest(f"apr_{next(_ids)}", tool, arguments, requested_by, reason)
