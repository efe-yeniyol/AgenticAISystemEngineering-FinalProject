"""Role definitions: a prompt file plus the tools that role is allowed to use."""
from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from pathlib import Path

from ..tools.catalog import ALL_TOOLS, EXTERNAL

PROMPTS = Path(__file__).parent / "prompts"


@cache
def load_prompt(name: str) -> str:
    return (PROMPTS / f"{name}.md").read_text(encoding="utf-8")


@dataclass(frozen=True)
class Role:
    name: str
    prompt: str
    tools: tuple[str, ...]

    @property
    def system(self) -> str:
        return load_prompt(self.prompt) + "\n\n" + load_prompt("common")


ROLES: dict[str, Role] = {
    # Multi-agent team (V2). Least privilege: only the lead can request real-world actions.
    "lead": Role("lead", "lead", ("delegate", "ask_user", "list_files", "read_file", "get_pull_request", *EXTERNAL)),
    "engineer": Role("engineer", "engineer", ("list_files", "read_file", "write_file", "search_code", "run_tests")),
    "reviewer": Role("reviewer", "reviewer", ("list_files", "read_file", "search_code", "run_tests",
                                              "get_pull_request", "post_review")),
    "designer": Role("designer", "designer", ("list_files", "read_file", "get_design_tokens", "check_contrast",
                                              "write_design_spec")),
    "pm": Role("pm", "pm", ("list_files", "read_file", "create_ticket")),
    # Single agent (V1): one role with every tool.
    "generalist": Role("generalist", "generalist", tuple(t.name for t in ALL_TOOLS)),
}
