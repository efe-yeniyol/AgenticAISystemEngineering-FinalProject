"""Provider-neutral types.

Every provider keeps the message history in its *own native format* inside a
`Conversation`. The agent loop only sees `Turn`, `ToolCall` and `Usage`, so the
same loop runs unchanged on Claude, OpenAI, Gemini, DeepSeek or the mock.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ToolSpec:
    name: str
    description: str
    parameters: dict[str, Any]  # JSON Schema (type: object)


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0

    def __iadd__(self, other: "Usage") -> "Usage":
        self.input_tokens += other.input_tokens
        self.output_tokens += other.output_tokens
        return self


@dataclass
class Turn:
    text: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    usage: Usage = field(default_factory=Usage)
    stop: str = "end"  # end | tool_use | refusal | max_tokens | error
    model: str = ""


@dataclass
class ToolResult:
    call: ToolCall
    content: str
    is_error: bool = False


class Conversation(ABC):
    """One agent's running dialogue with a model."""

    @abstractmethod
    def add_user(self, text: str) -> None: ...

    @abstractmethod
    def step(self) -> Turn: ...

    @abstractmethod
    def add_tool_results(self, results: list[ToolResult]) -> None: ...


class Provider(ABC):
    name: str = "base"

    def __init__(self, model: str):
        self.model = model

    @abstractmethod
    def conversation(self, system: str, tools: list[ToolSpec]) -> Conversation: ...
