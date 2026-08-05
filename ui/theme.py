"""Theme helpers shared by UI widgets."""
from __future__ import annotations

from qfluentwidgets import isDarkTheme


def palette() -> dict:
    """Return the current light/dark palette."""
    if isDarkTheme():
        return {
            "window": "#111827",
            "surface": "#151922",
            "surface_alt": "#1c2230",
            "table": "#171c25",
            "table_alt": "#20242c",
            "header": "#222a38",
            "border": "#303746",
            "text": "#e5e7eb",
            "title": "#f8fafc",
            "muted": "#9aa4b2",
            "empty": "#7d8796",
            "selection": "#263a5e",
            "grid": "#303746",
            "chart_bg": "#111827",
            "chart_text": "#d1d5db",
            "chart_grid": "#374151",
            "control": "#1c2230",
            "progress_bg": "#242b38",
            "primary": "#2f80ed",
            "error": "#ff6b6b",
        }

    return {
        "window": "#f3f6fb",
        "surface": "#ffffff",
        "surface_alt": "#f8fafc",
        "table": "#ffffff",
        "table_alt": "#f4f7fb",
        "header": "#eef2f7",
        "border": "#d9e1ec",
        "text": "#1f2937",
        "title": "#111827",
        "muted": "#64748b",
        "empty": "#8a94a6",
        "selection": "#dbeafe",
        "grid": "#d7dee9",
        "chart_bg": "#ffffff",
        "chart_text": "#334155",
        "chart_grid": "#d4dbe7",
        "control": "#ffffff",
        "progress_bg": "#e6ebf2",
        "primary": "#2563eb",
        "error": "#dc2626",
    }


def table_item_background(row: int = 0) -> str:
    p = palette()
    return p["table_alt"] if row % 2 == 0 else p["table"]
