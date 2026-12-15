"""FastAPI server for the web UI: start runs, stream trace events (SSE), answer approvals."""
from __future__ import annotations

import asyncio
import difflib
import itertools
import json
import threading
from dataclasses import asdict
from pathlib import Path

import yaml
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from agentteam.approval import WebPolicy
from agentteam.config import env
from agentteam.eval.experiment import CASES_FILE
from agentteam.llm import available_providers
from agentteam.orchestration import run_task
from agentteam.trace import Trace

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="TaskNest Crew")
app.mount("/static", StaticFiles(directory=STATIC), name="static")

_ids = itertools.count(1)
RUNS: dict[str, dict] = {}


class RunRequest(BaseModel):
    task: str
    version: str = "team"
    provider: str | None = None


class Decision(BaseModel):
    decision: str  # approve | deny


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/config")
def config():
    examples = [{"id": c["id"], "title": c["title"], "task": c["task"], "category": c["category"]}
                for c in yaml.safe_load(CASES_FILE.read_text(encoding="utf-8"))]
    return {"providers": available_providers(), "default_provider": env("LLM_PROVIDER", "mock"), "examples": examples}


def _diffs(ws) -> list[dict]:
    out = []
    for rel in ws.changed_files():
        path = ws.root / rel
        before = ws.original.get(path, b"").decode("utf-8", "replace").splitlines()
        after = path.read_text(encoding="utf-8").splitlines()
        diff = "\n".join(difflib.unified_diff(before, after, f"a/{rel}", f"b/{rel}", lineterm="", n=2))
        out.append({"path": rel, "diff": diff[:12000]})
    return out


@app.post("/api/runs")
def start_run(req: RunRequest):
    run_id = f"run_{next(_ids)}"
    state = {"events": [], "done": False, "policy": None}
    trace = Trace()
    trace.listeners.append(lambda e: state["events"].append({"kind": "event", **asdict(e)}))
    policy = WebPolicy(notify=lambda r: None)
    state["policy"] = policy
    RUNS[run_id] = state

    def work():
        out = run_task(req.task, req.version, req.provider, policy=policy, trace=trace)
        ws = out.ctx.workspace
        state["events"].append({"kind": "done", "final": out.final, "stopped": out.stopped, "metrics": out.metrics,
                                "state": {"diffs": _diffs(ws), "tickets": ws.tickets, "reviews": ws.reviews,
                                          "outbox": ws.outbox, "questions": ws.questions}})
        state["done"] = True
        ws.close()

    threading.Thread(target=work, daemon=True).start()
    return {"run_id": run_id}


@app.get("/api/runs/{run_id}/stream")
async def stream(run_id: str):
    if run_id not in RUNS:
        raise HTTPException(404)
    state = RUNS[run_id]

    async def gen():
        sent = 0
        while True:
            events = state["events"]
            while sent < len(events):
                yield f"data: {json.dumps(events[sent], ensure_ascii=False, default=str)}\n\n"
                sent += 1
            if state["done"] and sent >= len(state["events"]):
                break
            await asyncio.sleep(0.2)

    return StreamingResponse(gen(), media_type="text/event-stream")


@app.post("/api/runs/{run_id}/approvals/{request_id}")
def decide(run_id: str, request_id: str, body: Decision):
    state = RUNS.get(run_id)
    if not state or not state["policy"].resolve(request_id, body.decision):
        raise HTTPException(404, "No pending approval with that id")
    return {"ok": True}
