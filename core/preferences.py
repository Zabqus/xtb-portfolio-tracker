"""Trwałe preferencje użytkownika (motyw itd.) — plik lokalny jak watchlist.json."""

from __future__ import annotations

import json
from typing import Any

from core.paths import data_path

PREFERENCES_PATH = data_path("user_preferences.json")


def load_preferences() -> dict[str, Any]:
    if not PREFERENCES_PATH.exists():
        return {}
    try:
        data = json.loads(PREFERENCES_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def save_preference(key: str, value: Any) -> None:
    prefs = load_preferences()
    prefs[key] = value
    PREFERENCES_PATH.write_text(
        json.dumps(prefs, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
