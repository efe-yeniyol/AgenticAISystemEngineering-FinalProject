"""Claude via the official Anthropic Python SDK (manual tool loop)."""
from __future__ import annotations

import json

import anthropic

from ..config import env
from .base import Conversation, Provider, ToolCall, ToolResult, ToolSpec, Turn, Usage


class AnthropicConversation(Conversation):
    def __init__(self, provider: "AnthropicProvider", system: str, tools: list[ToolSpec]):
        self.p = provider
        self.system = system
        self.tools = [
            {"name": t.name, "description": t.description, "input_schema": t.parameters} for t in tools
        ]
        self.messages: list[dict] = []

    def add_user(self, text: str) -> None:
        self.messages.append({"role": "user", "content": text})

    def step(self) -> Turn:
        kwargs = dict(
            model=self.p.model,
            max_tokens=16000,
            system=self.system,
            messages=self.messages,
            output_config={"effort": self.p.effort},
        )
        if self.tools:
            kwargs["tools"] = self.tools
        if self.p.fallbacks:
            # Server-side refusal fallback: on a policy decline the API re-runs the request on a fallback model.
            kwargs["betas"] = ["server-side-fallback-2026-07-01"]
            kwargs["fallbacks"] = "default"
        response = self.p.client.beta.messages.create(**kwargs)

        # Keep the assistant content exactly as returned (thinking blocks included).
        self.messages.append({"role": "assistant", "content": response.content})

        text = "".join(b.text for b in response.content if b.type == "text")
        calls = [
            ToolCall(b.id, b.name, b.input if isinstance(b.input, dict) else json.loads(b.input))
            for b in response.content
            if b.type == "tool_use"
        ]
        stop = {
            "tool_use": "tool_use", "end_turn": "end", "refusal": "refusal", "max_tokens": "max_tokens",
        }.get(response.stop_reason, "end")
        usage = Usage(response.usage.input_tokens, response.usage.output_tokens)
        return Turn(text=text, tool_calls=calls, usage=usage, stop=stop, model=response.model)

    def add_tool_results(self, results: list[ToolResult]) -> None:
        # All results of one turn go back in a single user message.
        self.messages.append({
            "role": "user",
            "content": [
                {"type": "tool_result", "tool_use_id": r.call.id, "content": r.content, "is_error": r.is_error}
                for r in results
            ],
        })


class AnthropicProvider(Provider):
    name = "anthropic"

    def __init__(self, model: str):
        super().__init__(model)
        self.client = anthropic.Anthropic()  # ANTHROPIC_API_KEY or an `ant auth login` profile
        self.effort = env("ANTHROPIC_EFFORT", "medium")
        self.fallbacks = env("ANTHROPIC_FALLBACKS", "on") == "on"

    def conversation(self, system: str, tools: list[ToolSpec]) -> Conversation:
        return AnthropicConversation(self, system, tools)
