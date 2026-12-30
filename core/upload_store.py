"""Trwały zapis ostatnio wgranych eksportów XTB (jedno lub wiele kont).

Streamlit trzyma wgrany plik tylko w pamięci sesji — po restarcie kontenera
trzeba go wgrywać od nowa. Tu zapisujemy surowe bajty uploadów do katalogu
danych (``XTB_DATA_DIR``/``last_upload``), żeby aplikacja mogła sama wczytać
ostatnie pliki po starcie, a job w tle miał z czego liczyć snapshoty.

Obsługujemy dowolną liczbę kont — bloby ``account{i}.bin`` + ``manifest.json``
z metadanymi. Manifest zapisywany jest na końcu — jeśli istnieje i daje się
sparsować, bloby na pewno są już na dysku. Odczyt idzie po kolejności wpisów w
manifeście, więc rozumie też stary format (sloty ``primary``/``secondary``).
"""

from __future__ import annotations

import io
import json
import shutil
from datetime import datetime, timezone
from typing import Any

from core.paths import data_path

MANIFEST_NAME = "manifest.json"


class StoredUpload(io.BytesIO):
    """Plikopodobny obiekt zgodny z tym, czego oczekuje ``process_uploads``."""

    def __init__(self, data: bytes, name: str) -> None:
        super().__init__(data)
        self.name = name


def _dir():
    """Katalog na ostatni upload (liczony leniwie, by respektować XTB_DATA_DIR)."""
    return data_path("last_upload")


def _read_bytes(uploaded) -> bytes:
    """Surowe bajty z obiektu uploadu (Streamlit UploadedFile lub StoredUpload)."""
    if uploaded is None:
        return b""
    if hasattr(uploaded, "getvalue"):
        return bytes(uploaded.getvalue())
    uploaded.seek(0)
    return bytes(uploaded.read())


def save_uploads(*uploads, multi: bool = False) -> None:
    """Zapisuje dowolną liczbę plików uploadu wraz z manifestem.

    ``None`` w liście jest pomijany; gdy nie zostaje żaden plik — czyści
    zapisany stan.
    """
    present = [u for u in uploads if u is not None]
    if not present:
        clear_uploads()
        return

    directory = _dir()
    # Czyścimy katalog, by nie zostawały osierocone bloby po poprzednim zapisie
    # (np. gdy wcześniej było więcej kont niż teraz).
    shutil.rmtree(directory, ignore_errors=True)
    directory.mkdir(parents=True, exist_ok=True)

    files_meta: list[dict[str, Any]] = []
    for idx, uploaded in enumerate(present):
        slot = f"account{idx}"
        blob_name = f"{slot}.bin"
        (directory / blob_name).write_bytes(_read_bytes(uploaded))
        files_meta.append(
            {
                "slot": slot,
                "name": getattr(uploaded, "name", f"{slot}.xlsx"),
                "stored": blob_name,
            }
        )

    manifest = {
        "saved_at": datetime.now(timezone.utc).isoformat(),
        "multi": bool(multi),
        "files": files_meta,
    }
    # Manifest na końcu — jego obecność gwarantuje, że bloby już są.
    (directory / MANIFEST_NAME).write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def _load_manifest() -> dict | None:
    path = _dir() / MANIFEST_NAME
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None
    if not isinstance(data, dict) or not data.get("files"):
        return None
    return data


def has_saved_upload() -> bool:
    """Czy na dysku jest poprawny zapisany upload."""
    return _load_manifest() is not None


def saved_upload_info() -> dict | None:
    """Metadane zapisanego uploadu do pokazania w UI, albo ``None``.

    Zwraca ``{"saved_at", "multi", "names"}``.
    """
    manifest = _load_manifest()
    if manifest is None:
        return None
    return {
        "saved_at": manifest.get("saved_at"),
        "multi": bool(manifest.get("multi", False)),
        "names": [f.get("name", "") for f in manifest.get("files", [])],
    }


def load_uploads() -> tuple[list[StoredUpload], bool]:
    """Odtwarza zapisane uploady.

    Zwraca ``(uploady, multi)`` — listę w kolejności z manifestu (rozumie też
    stary format z ``primary``/``secondary``). ``([], False)`` gdy brak lub plik
    uszkodzony.
    """
    manifest = _load_manifest()
    if manifest is None:
        return [], False

    directory = _dir()
    restored: list[StoredUpload] = []
    for idx, meta in enumerate(manifest.get("files", [])):
        stored = meta.get("stored")
        if not stored:
            continue
        blob = directory / stored
        if not blob.exists():
            continue
        try:
            data = blob.read_bytes()
        except OSError:
            continue
        name = str(meta.get("name") or f"account{idx}.xlsx")
        restored.append(StoredUpload(data, name))

    if not restored:
        return [], False
    return restored, bool(manifest.get("multi", False))


def clear_uploads() -> None:
    """Usuwa zapisany upload (katalog ``last_upload``)."""
    directory = _dir()
    if directory.exists():
        shutil.rmtree(directory, ignore_errors=True)
