"""Centralne ścieżki do plików danych użytkownika.

Domyślnie pliki JSON (watchlista, preferencje, snapshoty, tagi, ledżery
podatkowe itd.) zapisywane są w katalogu głównym projektu — tak jak dotąd przy
uruchomieniu lokalnym. W kontenerze wystarczy ustawić zmienną środowiskową
``XTB_DATA_DIR`` (np. ``/data``), żeby wszystkie te pliki trafiały do jednego,
montowalnego katalogu i przeżywały przebudowę obrazu.
"""

from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

_env_dir = os.environ.get("XTB_DATA_DIR", "").strip()
if _env_dir:
    DATA_DIR = Path(_env_dir).expanduser().resolve()
    DATA_DIR.mkdir(parents=True, exist_ok=True)
else:
    DATA_DIR = PROJECT_ROOT


def data_path(name: str) -> Path:
    """Ścieżka do pliku danych użytkownika ``name`` (w ``XTB_DATA_DIR`` lub w katalogu projektu)."""
    return DATA_DIR / name
