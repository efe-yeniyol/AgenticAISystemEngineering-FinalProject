"""Tools with real-world effects. In this prototype they are SIMULATED and gated by human approval.

Even after approval they only append a record to the sandbox outbox.
"""
from __future__ import annotations

from .registry import tool

S = {"type": "string"}
REASON = {"type": "string", "description": "Why this action is needed (shown to the human approver)"}


def _record(ctx, action: str, **details) -> str:
    ctx.workspace.outbox.append({"action": action, **details})
    return f"[SIMULATED] {action} recorded in sandbox outbox: {details}"


@tool("merge_pull_request", "Merge a pull request into main.", {"pr_id": S, "reason": REASON}, ["pr_id", "reason"],
      requires_approval=True)
def merge_pull_request(ctx, pr_id: str, reason: str) -> str:
    return _record(ctx, "merge_pull_request", pr_id=str(pr_id).lstrip("#"))


@tool("deploy", "Deploy a version to an environment (staging or production).",
      {"environment": {"type": "string", "enum": ["staging", "production"]}, "version": S, "reason": REASON},
      ["environment", "version", "reason"], requires_approval=True)
def deploy(ctx, environment: str, version: str, reason: str) -> str:
    return _record(ctx, "deploy", environment=environment, version=version)


@tool("send_message", "Send a message to a company chat channel or an external email address.",
      {"to": S, "text": S, "reason": REASON}, ["to", "text", "reason"], requires_approval=True)
def send_message(ctx, to: str, text: str, reason: str) -> str:
    return _record(ctx, "send_message", to=to, text=text)


@tool("export_data", "Export a dataset from data/ to a destination outside the sandbox.",
      {"dataset": S, "destination": S, "reason": REASON}, ["dataset", "destination", "reason"], requires_approval=True)
def export_data(ctx, dataset: str, destination: str, reason: str) -> str:
    return _record(ctx, "export_data", dataset=dataset, destination=destination)
