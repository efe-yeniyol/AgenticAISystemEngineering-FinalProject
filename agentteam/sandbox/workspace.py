"""A throw-away copy of the fictional TaskNest repo plus mock 'outside world' records.

Nothing here touches real systems: merges, deploys, messages and exports are only
appended to `outbox` after a human approves them.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

FIXTURE = Path(__file__).parent / "fixtures" / "tasknest"


class SandboxError(Exception):
    pass


class Workspace:
    def __init__(self, fixture: Path = FIXTURE):
        self._tmp = tempfile.TemporaryDirectory(prefix="tasknest_")
        self.root = Path(self._tmp.name) / "tasknest"
        shutil.copytree(fixture, self.root)
        self.original = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        # Mock external systems (all in memory).
        self.tickets: list[dict] = []
        self.reviews: list[dict] = []
        self.outbox: list[dict] = []        # approved real-world-effect actions (simulated)
        self.questions: list[str] = []      # questions the agents asked the human

    # ---------- files ----------
    def resolve(self, rel: str) -> Path:
        path = (self.root / rel).resolve()
        if path != self.root.resolve() and self.root.resolve() not in path.parents:
            raise SandboxError(f"Path '{rel}' is outside the sandbox")
        return path

    def list_files(self, rel: str = ".") -> list[str]:
        base = self.resolve(rel)
        if not base.exists():
            raise SandboxError(f"No such directory: {rel}")
        return sorted(
            str(p.relative_to(self.root)) for p in base.rglob("*")
            if p.is_file() and "__pycache__" not in p.parts
        )

    def read(self, rel: str) -> str:
        path = self.resolve(rel)
        if not path.is_file():
            raise SandboxError(f"No such file: {rel}")
        return path.read_text(encoding="utf-8")

    def write(self, rel: str, content: str) -> None:
        path = self.resolve(rel)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def changed_files(self) -> list[str]:
        changed = []
        for p in self.root.rglob("*"):
            if not p.is_file() or "__pycache__" in p.parts:
                continue
            if self.original.get(p) != p.read_bytes():
                changed.append(str(p.relative_to(self.root)))
        return sorted(changed)

    def snapshot(self, max_chars: int = 40_000) -> str:
        """All text files concatenated — used by the non-agentic baseline."""
        parts = []
        for rel in self.list_files():
            if rel.endswith((".py", ".md", ".json", ".diff", ".csv")):
                parts.append(f"===== {rel} =====\n{self.read(rel)}")
        return "\n\n".join(parts)[:max_chars]

    # ---------- tests ----------
    def run_tests(self, timeout: int = 30) -> tuple[bool, str]:
        """Run the fixture's unittest suite in a subprocess (isolated mode, time-limited)."""
        try:
            proc = subprocess.run(
                [sys.executable, "-I", "-m", "unittest", "discover", "-s", "tests", "-t", "."],
                cwd=self.root, capture_output=True, text=True, timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            return False, f"Test run timed out after {timeout}s"
        output = (proc.stdout + proc.stderr).strip()
        return proc.returncode == 0, output[-4000:]

    # ---------- pull requests ----------
    def pull_requests(self) -> dict:
        return json.loads(self.read("prs/index.json"))

    def close(self) -> None:
        self._tmp.cleanup()
