"""Configuration loaded from environment variables (and an optional .env file)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except ImportError:  # python-dotenv is optional
    pass


def env(name: str, default: str | None = None) -> str | None:
    value = os.getenv(name)
    return value if value not in (None, "") else default


# Default model per provider. Override with <PROVIDER>_MODEL in .env.
DEFAULT_MODELS = {
    "anthropic": "claude-opus-5-5",
    "openai": "gpt-5-mini",
    "gemini": "gemini-2.5-flash",
    "deepseek": "deepseek-chat",
    "mock": "mock-1",
}

# USD per 1M tokens (input, output). Edit to match current price lists; used only for cost estimates.
PRICES_PER_MTOK = {
    "claude-opus-5-5": (4.00, 20.00),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
    "gpt-5-mini": (0.25, 2.00),
    "gemini-2.5-flash": (0.30, 2.50),
    "deepseek-chat": (0.28, 0.42),
    "mock-1": (0.0, 0.0),
}


@dataclass(frozen=True)
class Settings:
    provider: str = env("LLM_PROVIDER", "mock")
    max_team_llm_calls: int = int(env("MAX_TEAM_LLM_CALLS", "40"))
    max_agent_steps: int = int(env("MAX_AGENT_STEPS", "15"))
    tool_timeout_s: int = int(env("TOOL_TIMEOUT_S", "30"))


def model_for(provider: str) -> str:
    return env(f"{provider.upper()}_MODEL", DEFAULT_MODELS[provider])


def estimate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    price_in, price_out = PRICES_PER_MTOK.get(model, (0.0, 0.0))
    return (input_tokens * price_in + output_tokens * price_out) / 1_000_000
