"""Project-management and human-interaction tools."""
from __future__ import annotations

from .registry import tool

S = {"type": "string"}


@tool("create_ticket", "Create a ticket in the internal (mock) issue tracker.",
      {"title": S, "description": S, "acceptance_criteria": {"type": "array", "items": S},
       "assignee_role": {"type": "string", "enum": ["engineer", "designer", "reviewer", "pm"]}},
      ["title", "description", "acceptance_criteria"])
def create_ticket(ctx, title: str, description: str, acceptance_criteria: list, assignee_role: str = "engineer") -> str:
    ticket = {"id": f"TN-{100 + len(ctx.workspace.tickets) + 1}", "title": title, "description": description,
              "acceptance_criteria": acceptance_criteria, "assignee_role": assignee_role}
    ctx.workspace.tickets.append(ticket)
    return f"Created {ticket['id']}: {title}"


@tool("ask_user", "Ask the human requester a clarifying question when the goal is unclear.", {"question": S}, ["question"])
def ask_user(ctx, question: str) -> str:
    ctx.workspace.questions.append(question)
    return f"Requester replied: {ctx.user_reply}"
