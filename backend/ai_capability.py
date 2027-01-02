"""Capability profile tiers (Lite / Standard / Max) for the AI assistant.

Scales tool sets, prompt length, briefing size, result caps, and lookup rounds
automatically so the assistant works well from a small local model on an older
laptop (<= 8B or small context window) up to frontier cloud models.
"""

from __future__ import annotations

import re
from typing import Any

TIERS: tuple[str, ...] = ("lite", "standard", "max")
TIER_SETTINGS: tuple[str, ...] = ("auto", "lite", "standard", "max")

PROFILES: dict[str, dict[str, Any]] = {
    "lite": {
        "tier": "lite",
        "label": "Lite",
        "tool_set": "lite",
        "max_rounds": 2,
        "parallel_hint": False,
        "briefing_chars": 2500,
        "result_cap": 2000,
        "prompt": "compact",
        "default_depth": "summary",
        "max_tools": 8,
        "max_batch_actions": 5,
    },
    "standard": {
        "tier": "standard",
        "label": "Standard",
        "tool_set": "standard",
        "max_rounds": 4,
        "parallel_hint": False,
        "briefing_chars": 9000,
        "result_cap": 4000,
        "prompt": "full",
        "default_depth": "summary",
        "max_tools": 10,
        "max_batch_actions": 10,
    },
    "max": {
        "tier": "max",
        "label": "Max",
        "tool_set": "max",
        "max_rounds": 8,
        "parallel_hint": True,
        "briefing_chars": 24000,
        "result_cap": 6000,
        "prompt": "full",
        "default_depth": "detail",
        "max_tools": 99,
        "max_batch_actions": 20,
    },
}

_CLOUD_SMALL_RE = re.compile(r"\b(haiku|mini|flash|nano|lite)\b|[-_:/](?:haiku|mini|flash|nano|lite)(?:[-_:/\.]|$)", re.IGNORECASE)
_MOE_PARAM_RE = re.compile(r"(?<![a-z0-9])(\d{1,2})\s*[xX]\s*(\d+(?:\.\d+)?)\s*[bB](?![a-z0-9])")
_PARAM_RE = re.compile(r"(?<![a-z0-9])(\d+(?:\.\d+)?)\s*[bB](?![a-z0-9])")


def parse_param_size_b(text: str | None) -> float | None:
    """Extract parameter count in billions (e.g. '8B', 'qwen2.5:7b-instruct', '8x7b' -> 56.0)."""
    s = str(text or "").strip()
    if not s:
        return None
    m_moe = _MOE_PARAM_RE.search(s)
    if m_moe:
        try:
            return float(m_moe.group(1)) * float(m_moe.group(2))
        except ValueError:
            return None
    m = _PARAM_RE.search(s)
    if m:
        try:
            return float(m.group(1))
        except ValueError:
            return None
    return None


def get_profile(tier: str | None) -> dict[str, Any]:
    t = str(tier or "standard").strip().lower()
    return dict(PROFILES.get(t, PROFILES["standard"]))


def resolve_tier(
    cfg: dict[str, Any],
    window: int | None,
    settings: dict[str, str] | None = None,
    param_size: str = "",
) -> tuple[str, str]:
    """Return (tier, source) where tier is lite|standard|max and source is manual|auto."""
    s = settings or {}
    override = str(s.get("ai_capability_tier") or "auto").strip().lower()
    if override in TIERS:
        return override, "manual"

    model = str((cfg or {}).get("model") or "")
    local = bool((cfg or {}).get("local"))
    win = int(window or 0)

    if not local:
        if _CLOUD_SMALL_RE.search(model):
            return "standard", "auto"
        return "max", "auto"

    # Local model: parameter size from Ollama /api/show details wins, else model name regex.
    b = parse_param_size_b(param_size)
    if b is None:
        b = parse_param_size_b(model)

    if (b is not None and b <= 8.0) or (win > 0 and win < 12000):
        return "lite", "auto"
    if (b is not None and b <= 32.0) or (win > 0 and win < 48000):
        return "standard", "auto"
    return "max", "auto"


def info_for(
    cfg: dict[str, Any],
    window: int | None,
    settings: dict[str, str] | None = None,
    param_size: str = "",
) -> dict[str, Any]:
    tier, source = resolve_tier(cfg, window, settings, param_size=param_size)
    prof = get_profile(tier)
    return {
        "tier": tier,
        "source": source,
        "label": prof["label"],
        "profile": prof,
    }
