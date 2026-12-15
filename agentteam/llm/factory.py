"""Pick a provider by name; keys and models come from environment variables."""
from __future__ import annotations

from ..config import env, model_for
from .base import Provider

KEY_VARS = {
    "anthropic": "ANTHROPIC_API_KEY",
    "openai": "OPENAI_API_KEY",
    "gemini": "GEMINI_API_KEY",
    "deepseek": "DEEPSEEK_API_KEY",
}


def available_providers() -> list[str]:
    """Providers whose API key is set, plus the offline mock."""
    return [name for name, var in KEY_VARS.items() if env(var)] + ["mock"]


def get_provider(name: str | None = None, model: str | None = None) -> Provider:
    name = (name or env("LLM_PROVIDER", "mock")).lower()
    model = model or model_for(name)
    if name == "anthropic":
        from .anthropic_provider import AnthropicProvider

        return AnthropicProvider(model)
    if name in ("openai", "gemini", "deepseek"):
        from .openai_compatible import OpenAICompatibleProvider

        return OpenAICompatibleProvider(name, model)
    if name == "mock":
        from .mock import MockProvider

        return MockProvider(model)
    raise ValueError(f"Unknown provider '{name}'. Use one of: anthropic, openai, gemini, deepseek, mock")
