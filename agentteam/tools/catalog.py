"""All tools, and named tool sets per role."""
from __future__ import annotations

from . import design, external, project, quality, repo
from .registry import Tool

ALL_TOOLS: list[Tool] = [
    repo.list_files, repo.read_file, repo.write_file, repo.search_code,
    quality.run_tests, quality.get_pull_request, quality.post_review,
    design.get_design_tokens, design.check_contrast, design.write_design_spec,
    project.create_ticket, project.ask_user,
    external.merge_pull_request, external.deploy, external.send_message, external.export_data,
]
_BY_NAME = {t.name: t for t in ALL_TOOLS}

EXTERNAL = ["merge_pull_request", "deploy", "send_message", "export_data"]


def by_names(names: list[str]) -> list[Tool]:
    return [_BY_NAME[n] for n in names]
