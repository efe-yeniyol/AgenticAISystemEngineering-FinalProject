"""OpenAI, Gemini and DeepSeek through the official `openai` SDK (Chat Completions + tools).

Gemini and DeepSeek both publish OpenAI-compatible endpoints, so one class serves all three.
"""
from __future__ import annotations

import json

from openai import OpenAI

from ..config import env
from .base import Conversation, Provider, ToolCall, ToolResult, ToolSpec, Turn, Usage

ENDPOINTS = {
    "openai": (None, "OPENAI_API_KEY"),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai/", "GEMINI_API_KEY"),
    "deepseek": ("https://api.deepseek.com", "DEEPSEEK_API_KEY"),
}


class OpenAICompatibleConversation(Conversation):
    def __init__(self, provider: "OpenAICompatibleProvider", system: str, tools: list[ToolSpec]):
        self.p = provider
        self.tools = [
            {"type": "function", "function": {"name": t.name, "description": t.description, "parameters": t.parameters}}
            for t in tools
        ]
        self.messages: list[dict] = [{"role": "system", "content": system}]

    def add_user(self, text: str) -> None:
        self.messages.append({"role": "user", "content": text})

    def step(self) -> Turn:
        kwargs = dict(model=self.p.model, messages=self.messages)
        if self.tools:
            kwargs["tools"] = self.tools
        response = self.p.client.chat.completions.create(**kwargs)
        choice = response.choices[0]
        msg = choice.message

        assistant: dict = {"role": "assistant", "content": msg.content or ""}
        calls: list[ToolCall] = []
        if msg.tool_calls:
            assistant["tool_calls"] = [
                {"id": tc.id, "type": "function", "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                for tc in msg.tool_calls
            ]
            for tc in msg.tool_calls:
                try:
                    args = json.loads(tc.function.arguments or "{}")
                except json.JSONDecodeError:
                    args = {"__invalid_json__": tc.function.arguments}
                calls.append(ToolCall(tc.id, tc.function.name, args))
        self.messages.append(assistant)

        u = response.usage
        usage = Usage(getattr(u, "prompt_tokens", 0) or 0, getattr(u, "completion_tokens", 0) or 0)
        stop = "tool_use" if calls else {"length": "max_tokens", "content_filter": "refusal"}.get(choice.finish_reason, "end")
        return Turn(text=msg.content or "", tool_calls=calls, usage=usage, stop=stop, model=response.model)

    def add_tool_results(self, results: list[ToolResult]) -> None:
        for r in results:
            content = f"ERROR: {r.content}" if r.is_error else r.content
            self.messages.append({"role": "tool", "tool_call_id": r.call.id, "content": content})


class OpenAICompatibleProvider(Provider):
    def __init__(self, name: str, model: str):
        super().__init__(model)
        self.name = name
        base_url, key_var = ENDPOINTS[name]
        base_url = env(f"{name.upper()}_BASE_URL", base_url)
        self.client = OpenAI(api_key=env(key_var), base_url=base_url)

    def conversation(self, system: str, tools: list[ToolSpec]) -> Conversation:
        return OpenAICompatibleConversation(self, system, tools)
