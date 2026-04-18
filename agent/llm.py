"""
LLM routing helper — Claude first, local Ollama fallback.

Usage:
    from agent.llm import completion
    resp = completion(messages=[...], temperature=0.7)

Env vars:
    AGENT_MODEL_CLAUDE_API_KEY  — Anthropic API key (primary path)
    AGENT_MODEL_CLAUDE          — Claude model id (default: anthropic/claude-sonnet-4-5)
    AGENT_MODEL_FALLBACK        — local fallback model (default: ollama/gemma3:latest)
    AGENT_MODEL                 — legacy override; if it starts with "ollama/" it's
                                  treated as the fallback, otherwise as the primary.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

import litellm

log = logging.getLogger("afala-taqilun.llm")


# ── .env loading (best-effort) ────────────────────────────────────────────
def _load_env_once() -> None:
    if getattr(_load_env_once, "_done", False):
        return
    try:
        from dotenv import load_dotenv
    except ImportError:
        _load_env_once._done = True  # type: ignore[attr-defined]
        return
    # Walk up from this file to find a .env
    here = Path(__file__).resolve().parent
    for candidate in (here, *here.parents):
        env_path = candidate / ".env"
        if env_path.is_file():
            load_dotenv(env_path, override=False)
            break
    _load_env_once._done = True  # type: ignore[attr-defined]


_load_env_once()


# ── Model resolution ──────────────────────────────────────────────────────
DEFAULT_CLAUDE_MODEL = "anthropic/claude-sonnet-4-5"
DEFAULT_FALLBACK_MODEL = "ollama/gemma3:latest"


def _claude_model() -> str | None:
    api_key = os.environ.get("AGENT_MODEL_CLAUDE_API_KEY") or os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        return None
    model = os.environ.get("AGENT_MODEL_CLAUDE")
    if not model:
        legacy = os.environ.get("AGENT_MODEL", "")
        if legacy and not legacy.startswith("ollama/"):
            model = legacy
    return model or DEFAULT_CLAUDE_MODEL


def _fallback_model() -> str:
    explicit = os.environ.get("AGENT_MODEL_FALLBACK")
    if explicit:
        return explicit
    legacy = os.environ.get("AGENT_MODEL", "")
    if legacy.startswith("ollama/"):
        return legacy
    return DEFAULT_FALLBACK_MODEL


# ── Public API ────────────────────────────────────────────────────────────
def completion(**kwargs):
    """litellm.completion with Claude-primary, Ollama-fallback routing.

    Any `model` passed in kwargs is ignored — routing is controlled by env.
    Raises the fallback's exception if both paths fail.
    """
    kwargs.pop("model", None)
    kwargs.pop("api_key", None)

    claude_model = _claude_model()
    if claude_model:
        try:
            return litellm.completion(
                model=claude_model,
                api_key=os.environ.get("AGENT_MODEL_CLAUDE_API_KEY")
                or os.environ.get("ANTHROPIC_API_KEY"),
                **kwargs,
            )
        except Exception as exc:
            log.warning("Claude call failed (%s); falling back to local model.", exc)

    fallback = _fallback_model()
    return litellm.completion(model=fallback, **kwargs)


def describe_routing() -> str:
    primary = _claude_model() or "(none — no API key)"
    return f"primary={primary}  fallback={_fallback_model()}"
