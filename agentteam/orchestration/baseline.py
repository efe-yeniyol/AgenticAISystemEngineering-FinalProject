"""V0 — non-agentic baseline: one prompt, no tools. File edits in the answer are applied for grading."""
from __future__ import annotations

import re

from ..agents.roles import load_prompt
from ..context import RunContext
from ..llm.base import Provider

FILE_BLOCK = re.compile(r"```file:([^\n`]+)\n(.*?)```", re.DOTALL)


def run_baseline(task: str, provider: Provider, ctx: RunContext) -> tuple[str, str]:
    system = load_prompt("baseline") + "\n\n" + load_prompt("common")
    conv = provider.conversation(system, tools=[])
    conv.add_user(f"REQUEST:\n{task}\n\nREPOSITORY:\n{ctx.workspace.snapshot()}")
    ctx.charge_llm_call()
    turn = conv.step()
    ctx.trace.log("llm_call", "baseline", step=1, model=turn.model, stop=turn.stop,
                  input_tokens=turn.usage.input_tokens, output_tokens=turn.usage.output_tokens,
                  text=turn.text[:2000], tool_calls=[])
    for path, content in FILE_BLOCK.findall(turn.text):
        path = path.strip()
        if path.startswith(("data/", "prs/")):
            continue
        try:
            ctx.workspace.write(path, content)
            ctx.trace.log("note", "baseline", message=f"applied file block: {path}")
        except Exception as exc:  # noqa: BLE001
            ctx.trace.log("note", "baseline", message=f"could not apply {path}: {exc}")
    return turn.text, turn.stop
