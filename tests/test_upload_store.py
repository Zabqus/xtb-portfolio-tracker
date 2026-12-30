"""Trwały zapis i odczyt ostatniego uploadu XTB (core.upload_store)."""

from __future__ import annotations

import core.paths as paths
from core.upload_store import (
    StoredUpload,
    clear_uploads,
    has_saved_upload,
    load_uploads,
    save_uploads,
    saved_upload_info,
)


def test_single_upload_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path)

    assert has_saved_upload() is False
    assert load_uploads() == (None, None, False)

    save_uploads(StoredUpload(b"hello-xtb", "konto.xlsx"))

    assert has_saved_upload() is True
    primary, secondary, multi = load_uploads()
    assert primary is not None and secondary is None and multi is False
    assert primary.name == "konto.xlsx"
    assert primary.getvalue() == b"hello-xtb"

    info = saved_upload_info()
    assert info is not None
    assert info["names"] == ["konto.xlsx"]
    assert info["multi"] is False


def test_multi_upload_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path)

    save_uploads(
        StoredUpload(b"pln-bytes", "pln.xlsx"),
        StoredUpload(b"eur-bytes", "eur.xlsx"),
        multi=True,
    )

    primary, secondary, multi = load_uploads()
    assert multi is True
    assert primary.name == "pln.xlsx" and primary.getvalue() == b"pln-bytes"
    assert secondary.name == "eur.xlsx" and secondary.getvalue() == b"eur-bytes"
    assert saved_upload_info()["names"] == ["pln.xlsx", "eur.xlsx"]


def test_clear_and_empty_save(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path)

    save_uploads(StoredUpload(b"x", "a.xlsx"))
    assert has_saved_upload() is True

    clear_uploads()
    assert has_saved_upload() is False
    assert saved_upload_info() is None

    # Zapis dwóch None też czyści (i nie wywala się, gdy nic nie ma).
    save_uploads(None, None)
    assert has_saved_upload() is False


def test_corrupt_manifest_is_ignored(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path)

    save_uploads(StoredUpload(b"x", "a.xlsx"))
    (tmp_path / "last_upload" / "manifest.json").write_text("{ nie-json", encoding="utf-8")

    assert has_saved_upload() is False
    assert load_uploads() == (None, None, False)
