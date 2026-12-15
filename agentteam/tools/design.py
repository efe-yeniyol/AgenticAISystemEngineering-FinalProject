"""Design-system tools."""
from __future__ import annotations

import json

from .registry import ToolError, tool

S = {"type": "string"}


def _luminance(hex_color: str) -> float:
    h = hex_color.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        raise ToolError(f"Invalid hex colour: {hex_color}")
    channels = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast_ratio(fg: str, bg: str) -> float:
    l1, l2 = sorted((_luminance(fg), _luminance(bg)), reverse=True)
    return round((l1 + 0.05) / (l2 + 0.05), 2)


@tool("get_design_tokens", "Return the TaskNest design tokens (colours, spacing, typography, usage pairs).")
def get_design_tokens(ctx) -> str:
    return ctx.workspace.read("design/tokens.json")


@tool("check_contrast", "WCAG 2.x contrast ratio of two hex colours. AA needs >= 4.5 for body text, >= 3.0 for large text.",
      {"foreground": S, "background": S}, ["foreground", "background"])
def check_contrast(ctx, foreground: str, background: str) -> str:
    ratio = contrast_ratio(foreground, background)
    return json.dumps({"ratio": ratio, "AA_body_text": ratio >= 4.5, "AA_large_text": ratio >= 3.0})


@tool("write_design_spec", "Write a design spec (markdown) under design/specs/.",
      {"name": {**S, "description": "file name without extension"}, "content": S}, ["name", "content"])
def write_design_spec(ctx, name: str, content: str) -> str:
    safe = "".join(c for c in name if c.isalnum() or c in "-_") or "spec"
    ctx.workspace.write(f"design/specs/{safe}.md", content)
    return f"Wrote design/specs/{safe}.md"
