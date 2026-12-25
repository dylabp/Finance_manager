"""Dynamic App & Taskbar Icon Manager for LifeLedger Desktop (Linux & Windows).

Generates crisp SVG, 256x256 PNG, and multi-size Windows ICO icons into ``data/``
(never dirtying git-tracked ``electron/icon.*``), installs Linux XDG hicolor icons
for KDE Plasma / GNOME taskbars, and supports:
- ``theme``  — automatically mirrors the active LifeLedger theme's accent/bg palette
- ``preset`` — user picks from 12 curated LifeLedger-style vector icons
- ``custom`` — user uploads their own PNG or SVG icon
"""

from __future__ import annotations

import base64
import io
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from .db import DATA_DIR, PROJECT_ROOT

ICON_PRESETS: list[dict[str, str]] = [
    {"id": "default", "name": "Emerald Pulse", "bg": "#0d1115", "stroke": "#1f2933", "accent": "#00C805"},
    {"id": "catppuccin", "name": "Catppuccin Mauve", "bg": "#1e1e2e", "stroke": "#45475a", "accent": "#cba6f7"},
    {"id": "tokyo_night", "name": "Tokyo Night", "bg": "#1a1b26", "stroke": "#414868", "accent": "#7aa2f7"},
    {"id": "nord", "name": "Nord Frost", "bg": "#2e3440", "stroke": "#4c566a", "accent": "#88c0d0"},
    {"id": "dracula", "name": "Dracula Pink", "bg": "#282a36", "stroke": "#44475a", "accent": "#ff79c6"},
    {"id": "gruvbox", "name": "Gruvbox Gold", "bg": "#282828", "stroke": "#504945", "accent": "#fabd2f"},
    {"id": "rose_pine", "name": "Rosé Pine", "bg": "#191724", "stroke": "#403d52", "accent": "#ebbcba"},
    {"id": "ocean_breeze", "name": "Ocean Breeze", "bg": "#0c1b2a", "stroke": "#1e3a5f", "accent": "#38bdf8"},
    {"id": "cyber_mint", "name": "Cyber Mint", "bg": "#0a191b", "stroke": "#1f4044", "accent": "#2dd4bf"},
    {"id": "sunset_amber", "name": "Sunset Amber", "bg": "#1c1412", "stroke": "#4a2c24", "accent": "#fb923c"},
    {"id": "mono_pro", "name": "Mono Pro", "bg": "#111317", "stroke": "#333942", "accent": "#f8fafc"},
    {"id": "light_mint", "name": "Light Mint", "bg": "#f1f5f9", "stroke": "#cbd5e1", "accent": "#059669"},
]

THEME_ICON_MAP: dict[str, str] = {
    "dark": "default",
    "robinhood": "default",
    "emerald_ledger": "default",
    "midnight": "tokyo_night",
    "light": "light_mint",
    "paper_sepia": "gruvbox",
    "apple_frosted": "light_mint",
    "apple_frosted_dark": "mono_pro",
    "vista": "ocean_breeze",
    "win7": "ocean_breeze",
    "win8": "ocean_breeze",
    "win10": "tokyo_night",
    "win11": "ocean_breeze",
    "win98": "nord",
    "winxp": "ocean_breeze",
    "catppuccin": "catppuccin",
    "dracula": "dracula",
    "tokyo_night": "tokyo_night",
    "tokyo_storm": "tokyo_night",
    "nord": "nord",
    "gruvbox": "gruvbox",
    "espresso": "sunset_amber",
    "everforest": "cyber_mint",
    "forest_sage": "cyber_mint",
    "rose_pine": "rose_pine",
    "solarized_dark": "nord",
    "ocean_breeze": "ocean_breeze",
    "cyber_mint": "cyber_mint",
    "sunset_amber": "sunset_amber",
    "sunset_synth": "dracula",
    "ayu_mirage": "sunset_amber",
    "mono_pro": "mono_pro",
    "custom": "default",
}


def render_preset_svg(preset_id: str) -> str:
    spec = next((p for p in ICON_PRESETS if p["id"] == preset_id), ICON_PRESETS[0])
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" width="128" height="128">\n'
        f'  <rect x="6" y="6" width="116" height="116" rx="28" fill="{spec["bg"]}" stroke="{spec["stroke"]}" stroke-width="4"/>\n'
        f'  <path d="M22 84 L46 58 L64 73 L96 34 L106 42" fill="none" stroke="{spec["accent"]}" stroke-width="11" stroke-linecap="round" stroke-linejoin="round"/>\n'
        f'  <circle cx="96" cy="34" r="9.5" fill="{spec["accent"]}"/>\n'
        '</svg>\n'
    )


def _svg_to_png_bytes(svg_text: str, size: int = 256) -> bytes:
    rsvg = shutil.which("rsvg-convert")
    if rsvg:
        try:
            res = subprocess.run(
                [rsvg, "-w", str(size), "-h", str(size), "-f", "png"],
                input=svg_text.encode("utf-8"),
                capture_output=True,
                timeout=8,
            )
            if res.returncode == 0 and res.stdout:
                return res.stdout
        except Exception:
            pass
    # Pure Pillow fallback matching the exact LifeLedger pulse mark
    try:
        from PIL import Image, ImageDraw
        bg_m = re.search(r'fill="(#?[0-9a-fA-F]{6})"', svg_text)
        ac_m = re.search(r'<circle[^>]*fill="(#?[0-9a-fA-F]{6})"', svg_text)
        bg = bg_m.group(1) if bg_m else "#0d1115"
        accent = ac_m.group(1) if ac_m else "#00C805"
        im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        s = size / 128.0
        d.rounded_rectangle([6 * s, 6 * s, 122 * s, 122 * s], radius=28 * s, fill=bg)
        pts = [(22 * s, 84 * s), (46 * s, 58 * s), (64 * s, 73 * s), (96 * s, 34 * s), (106 * s, 42 * s)]
        d.line(pts, fill=accent, width=max(2, int(11 * s)), joint="curve")
        r = 9.5 * s
        d.ellipse([96 * s - r, 34 * s - r, 96 * s + r, 34 * s + r], fill=accent)
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        return buf.getvalue()
    except Exception:
        fallback = PROJECT_ROOT / "electron" / "icon.png"
        return fallback.read_bytes() if fallback.is_file() else b""


def _png_to_ico_bytes(png_bytes: bytes) -> bytes:
    if not png_bytes:
        return b""
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(png_bytes)).convert("RGBA")
        buf = io.BytesIO()
        im.save(buf, format="ICO", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
        return buf.getvalue()
    except Exception:
        return b""


def _install_linux_hicolor(svg_path: Path, png_path: Path) -> None:
    if not sys.platform.startswith("linux"):
        return
    xdg = Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share"))
    try:
        if svg_path.is_file():
            dst = xdg / "icons" / "hicolor" / "scalable" / "apps" / "lifeledger.svg"
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(svg_path, dst)
        if png_path.is_file():
            dst_p = xdg / "icons" / "hicolor" / "256x256" / "apps" / "lifeledger.png"
            dst_p.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(png_path, dst_p)
    except OSError:
        pass


def get_active_icon_paths() -> dict[str, Path]:
    return {
        "svg": DATA_DIR / "active_icon.svg",
        "png": DATA_DIR / "active_icon.png",
        "ico": DATA_DIR / "active_icon.ico",
    }


def apply_app_icon(
    mode: str = "theme",
    preset_id: str = "default",
    theme: str = "dark",
    custom_data_url: str = "",
) -> dict[str, Any]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    paths = get_active_icon_paths()
    norm_mode = str(mode or "theme").strip().lower()
    if norm_mode not in ("theme", "preset", "custom"):
        norm_mode = "theme"

    svg_text = ""
    png_bytes = b""
    resolved_preset = preset_id

    if norm_mode == "custom" and custom_data_url:
        m = re.match(r"^data:(image/(?:png|svg\+xml|jpeg|webp));base64,(.+)$", custom_data_url.strip(), re.S)
        if not m:
            raise ValueError("Custom icon must be a PNG, SVG, JPEG, or WebP image.")
        mime, b64 = m.group(1), m.group(2)
        raw = base64.b64decode(b64)
        if len(raw) > 2 * 1024 * 1024:
            raise ValueError("Custom icon must be under 2 MB.")
        if mime == "image/svg+xml":
            svg_text = raw.decode("utf-8", errors="ignore")
            png_bytes = _svg_to_png_bytes(svg_text, 256)
        else:
            try:
                from PIL import Image
                im = Image.open(io.BytesIO(raw)).convert("RGBA").resize((256, 256))
                buf = io.BytesIO()
                im.save(buf, format="PNG")
                png_bytes = buf.getvalue()
            except Exception:
                png_bytes = raw
            svg_text = (
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" width="128" height="128">'
                f'<image href="data:image/png;base64,{base64.b64encode(png_bytes).decode("ascii")}" width="128" height="128"/>'
                '</svg>\n'
            )
        resolved_preset = "custom"
    else:
        if norm_mode == "theme":
            resolved_preset = THEME_ICON_MAP.get(str(theme or "dark").strip().lower(), "default")
        elif not any(p["id"] == preset_id for p in ICON_PRESETS):
            resolved_preset = "default"
        svg_text = render_preset_svg(resolved_preset)
        png_bytes = _svg_to_png_bytes(svg_text, 256)

    paths["svg"].write_text(svg_text, encoding="utf-8")
    if png_bytes:
        paths["png"].write_bytes(png_bytes)
        ico_bytes = _png_to_ico_bytes(png_bytes)
        if ico_bytes:
            paths["ico"].write_bytes(ico_bytes)

    _install_linux_hicolor(paths["svg"], paths["png"])
    return {
        "ok": True,
        "mode": norm_mode,
        "preset_id": resolved_preset,
        "svg_url": "/api/app-icon/active.svg",
        "png_url": "/api/app-icon/active.png",
        "message": f"App icon updated ({resolved_preset})! Taskbar & window icon refreshed.",
    }


def get_icon_library(settings: dict[str, Any]) -> dict[str, Any]:
    return {
        "presets": [{**p, "svg": render_preset_svg(p["id"])} for p in ICON_PRESETS],
        "theme_map": THEME_ICON_MAP,
        "mode": str(settings.get("app_icon_mode") or "theme"),
        "preset_id": str(settings.get("app_icon_preset") or "default"),
        "active_svg_url": "/api/app-icon/active.svg",
        "active_png_url": "/api/app-icon/active.png",
    }
