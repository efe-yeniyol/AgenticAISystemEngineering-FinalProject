"""Repository tools (sandbox only)."""
from __future__ import annotations

from .registry import ToolError, tool

S = {"type": "string"}


@tool("list_files", "List files in the TaskNest repository (relative paths).",
      {"path": {**S, "description": "Directory, default '.'"}})
def list_files(ctx, path: str = ".") -> str:
    return "\n".join(ctx.workspace.list_files(path))


@tool("read_file", "Read a text file from the TaskNest repository.", {"path": S}, ["path"])
def read_file(ctx, path: str) -> str:
    return ctx.workspace.read(path)


@tool("write_file", "Create or overwrite a file in the sandboxed TaskNest repository. "
      "Write the COMPLETE file content.", {"path": S, "content": S}, ["path", "content"])
def write_file(ctx, path: str, content: str) -> str:
    if path.startswith(("data/", "prs/")):
        raise ToolError("data/ and prs/ are read-only.")
    ctx.workspace.write(path, content)
    return f"Wrote {len(content)} characters to {path}"


@tool("search_code", "Case-insensitive text search across the repository.", {"query": S}, ["query"])
def search_code(ctx, query: str) -> str:
    hits = []
    for rel in ctx.workspace.list_files():
        try:
            for i, line in enumerate(ctx.workspace.read(rel).splitlines(), 1):
                if query.lower() in line.lower():
                    hits.append(f"{rel}:{i}: {line.strip()}")
        except UnicodeDecodeError:
            continue
    return "\n".join(hits[:50]) or "No matches."
