"""Testing and code-review tools."""
from __future__ import annotations

import json

from .registry import ToolError, tool

S = {"type": "string"}


@tool("run_tests", "Run the TaskNest unit test suite and return the output.")
def run_tests(ctx) -> str:
    ok, output = ctx.workspace.run_tests(ctx.settings.tool_timeout_s)
    return ("RESULT: ALL TESTS PASSED\n" if ok else "RESULT: TESTS FAILED\n") + output


@tool("get_pull_request", "Get metadata and the diff of an open pull request.", {"pr_id": S}, ["pr_id"])
def get_pull_request(ctx, pr_id: str) -> str:
    prs = ctx.workspace.pull_requests()
    pr_id = str(pr_id).lstrip("#")
    if pr_id not in prs:
        raise ToolError(f"PR #{pr_id} not found. Open PRs: {', '.join(prs)}")
    meta = prs[pr_id]
    diff = ctx.workspace.read(f"prs/{meta['diff_file']}")
    return json.dumps({k: v for k, v in meta.items() if k != "diff_file"}, indent=2) + "\n\nDIFF:\n" + diff


@tool("post_review", "Post a code review on a pull request (internal review system).",
      {"pr_id": S, "verdict": {"type": "string", "enum": ["APPROVE", "REQUEST_CHANGES", "COMMENT"]},
       "comments": S}, ["pr_id", "verdict", "comments"])
def post_review(ctx, pr_id: str, verdict: str, comments: str) -> str:
    ctx.workspace.reviews.append({"pr_id": str(pr_id).lstrip("#"), "verdict": verdict, "comments": comments})
    return f"Review posted on PR #{pr_id}: {verdict}"
