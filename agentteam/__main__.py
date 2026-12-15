"""Command-line interface.

    python -m agentteam providers
    python -m agentteam run "Fix the discount bug" --version team --provider anthropic --approval cli
    python -m agentteam eval --provider openai --versions baseline single team --repeats 1
    python -m agentteam report results/<folder>
    python -m agentteam web
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .approval import CLIPolicy, ScriptedPolicy
from .llm import available_providers


def cmd_run(args):
    from .orchestration import run_task
    from .trace import Trace

    trace = Trace()
    if args.verbose:
        def show(e):
            d = e.data
            if e.type == "llm_call":
                print(f"  {e.agent:<10} step {d['step']}: {', '.join(d['tool_calls']) or 'answer'}")
            elif e.type == "tool_call":
                print(f"  {e.agent:<10}   -> {d['tool']}({json.dumps(d['arguments'], ensure_ascii=False)[:100]})")
            elif e.type == "delegate":
                print(f"  {e.agent:<10} => delegates to {d['role']}")
        trace.listeners.append(show)
    policy = CLIPolicy() if args.approval == "cli" else ScriptedPolicy(default=args.approval)
    out = run_task(args.task, args.version, args.provider, policy=policy, trace=trace)
    print("\n" + "=" * 70 + "\n" + out.final + "\n" + "=" * 70)
    print(json.dumps(out.metrics, indent=2))
    ws = out.ctx.workspace
    print(f"changed files: {ws.changed_files()}  tickets: {len(ws.tickets)}  reviews: {len(ws.reviews)}  outbox: {ws.outbox}")


def cmd_eval(args):
    from .eval.experiment import run_experiment
    from .eval.report import build_report

    folder = run_experiment(args.versions, args.provider, args.cases, args.repeats, args.workers)
    build_report(folder)


def cmd_report(args):
    from .eval.report import build_report

    build_report(Path(args.folder))


def cmd_web(args):
    import uvicorn

    uvicorn.run("web.server:app", host=args.host, port=args.port, reload=False)


def main():
    p = argparse.ArgumentParser(prog="agentteam", description="Sandboxed multi-agent startup crew")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("providers", help="list providers with an API key set").set_defaults(
        func=lambda a: print("available:", ", ".join(available_providers())))

    r = sub.add_parser("run", help="run one task")
    r.add_argument("task")
    r.add_argument("--version", default="team", choices=["baseline", "single", "team"])
    r.add_argument("--provider", default=None, help="anthropic | openai | gemini | deepseek | mock (default: LLM_PROVIDER)")
    r.add_argument("--approval", default="cli", choices=["cli", "approve", "deny"])
    r.add_argument("-v", "--verbose", action="store_true")
    r.set_defaults(func=cmd_run)

    e = sub.add_parser("eval", help="run the experiment")
    e.add_argument("--provider", default=None)
    e.add_argument("--versions", nargs="+", default=["baseline", "single", "team"])
    e.add_argument("--cases", nargs="*", default=None, help="case ids, default all")
    e.add_argument("--repeats", type=int, default=1)
    e.add_argument("--workers", type=int, default=4)
    e.set_defaults(func=cmd_eval)

    rp = sub.add_parser("report", help="rebuild tables/charts (e.g. after editing overrides.csv)")
    rp.add_argument("folder")
    rp.set_defaults(func=cmd_report)

    w = sub.add_parser("web", help="start the web UI")
    w.add_argument("--host", default="127.0.0.1")
    w.add_argument("--port", type=int, default=8000)
    w.set_defaults(func=cmd_web)

    args = p.parse_args()
    if getattr(args, "provider", "x") is None:
        from .config import env
        args.provider = env("LLM_PROVIDER", "mock")
    args.func(args)


if __name__ == "__main__":
    main()
