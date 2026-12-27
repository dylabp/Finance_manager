"""Integration catalog helpers: which module feeds which destination (Calendar, Reminders, My Day, Notifications).

The single source of truth is static/integrations_catalog.json. The desktop UI gets it via
/api/meta, and package_pwa.py bundles it for the Mobile PWA as integrations_catalog.js.
Every toggle is an ordinary row in the `settings` table, so it syncs like any other setting.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

CATALOG_PATH = Path(__file__).resolve().parent.parent / "static" / "integrations_catalog.json"
DESTINATIONS = ("calendar", "reminders", "my_day", "notifications")
_TRUE = ("true", "1", "yes", "on")


@lru_cache(maxsize=1)
def load_catalog() -> dict[str, Any]:
    try:
        return json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"version": 1, "destinations": [], "presets": [], "sources": []}


def _slot(source_id: str, dest: str) -> dict[str, Any] | None:
    for src in load_catalog().get("sources", []):
        if src.get("id") == source_id:
            slot = src.get(dest)
            return slot if isinstance(slot, dict) else None
    return None


@lru_cache(maxsize=1)
def _kind_index() -> dict[str, dict[str, dict[str, Any]]]:
    """dest -> event kind -> slot (so calendar code can ask about a kind directly)."""
    idx: dict[str, dict[str, dict[str, Any]]] = {d: {} for d in DESTINATIONS}
    for src in load_catalog().get("sources", []):
        for dest in DESTINATIONS:
            slot = src.get(dest)
            if isinstance(slot, dict):
                for kind in slot.get("kinds") or []:
                    idx[dest][kind] = slot
    return idx


def _on(settings: dict[str, str], slot: dict[str, Any]) -> bool:
    raw = settings.get(slot["key"])
    if raw is None or str(raw).strip() == "":
        return bool(slot.get("default", True))
    return str(raw).strip().lower() in _TRUE


def integration_on(settings: dict[str, str], dest: str, source_id: str) -> bool:
    """Is `source_id` allowed to appear in `dest`? Unknown sources stay on (never hide by accident)."""
    slot = _slot(source_id, dest)
    return True if slot is None else _on(settings, slot)


def kind_on(settings: dict[str, str], dest: str, kind: str) -> bool:
    """Is events of this `kind` allowed in `dest`? Kinds the catalog doesn't know stay on."""
    slot = _kind_index().get(dest, {}).get(kind)
    return True if slot is None else _on(settings, slot)


def default_settings() -> dict[str, str]:
    """Defaults for every integration toggle, as the 'true'/'false' strings the settings table stores."""
    out: dict[str, str] = {}
    for src in load_catalog().get("sources", []):
        for dest in DESTINATIONS:
            slot = src.get(dest)
            if isinstance(slot, dict) and slot.get("key"):
                out[slot["key"]] = "true" if slot.get("default", True) else "false"
    return out


def catalog_for_client() -> dict[str, Any]:
    return load_catalog()
