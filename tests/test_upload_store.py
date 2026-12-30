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
    assert load_uploads() == ([], False)

    save_uploads(StoredUpload(b"hello-xtb", "konto.xlsx"))

    assert has_saved_upload() is True
    uploads, multi = load_uploads()
    assert len(uploads) == 1 and multi is False
    assert uploads[0].name == "konto.xlsx"
    assert uploads[0].getvalue() == b"hello-xtb"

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

    uploads, multi = load_uploads()
    assert multi is True
    assert [u.name for u in uploads] == ["pln.xlsx", "eur.xlsx"]
    assert [u.getvalue() for u in uploads] == [b"pln-bytes", b"eur-bytes"]
    assert saved_upload_info()["names"] == ["pln.xlsx", "eur.xlsx"]


def test_three_account_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path)

    save_uploads(
        StoredUpload(b"pln", "pln.xlsx"),
        StoredUpload(b"eur", "eur.xlsx"),
        StoredUpload(b"usd", "usd.xlsx"),
        multi=True,
    )

    uploads, multi = load_uploads()
    assert multi is True
    assert [u.name for u in uploads] == ["pln.xlsx", "eur.xlsx", "usd.xlsx"]
    assert [u.getvalue() for u in uploads] == [b"pln", b"eur", b"usd"]
    assert saved_upload_info()["names"] == ["pln.xlsx", "eur.xlsx", "usd.xlsx"]


def test_none_entries_are_skipped(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path)

    save_uploads(StoredUpload(b"pln", "pln.xlsx"), None, StoredUpload(b"usd", "usd.xlsx"))

    uploads, _ = load_uploads()
    assert [u.name for u in uploads] == ["pln.xlsx", "usd.xlsx"]


def test_fewer_accounts_overwrites_old_blobs(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path)

    save_uploads(
        StoredUpload(b"pln", "pln.xlsx"),
        StoredUpload(b"eur", "eur.xlsx"),
        StoredUpload(b"usd", "usd.xlsx"),
        multi=True,
    )
    save_uploads(StoredUpload(b"pln2", "pln.xlsx"))

    uploads, multi = load_uploads()
    assert multi is False
    assert [u.name for u in uploads] == ["pln.xlsx"]
    assert uploads[0].getvalue() == b"pln2"
    # Brak osieroconych blobów po poprzednim (większym) zapisie.
    blobs = sorted(p.name for p in (tmp_path / "last_upload").glob("*.bin"))
    assert blobs == ["account0.bin"]


def test_clear_and_empty_save(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path)

    save_uploads(StoredUpload(b"x", "a.xlsx"))
    assert has_saved_upload() is True

    clear_uploads()
    assert has_saved_upload() is False
    assert saved_upload_info() is None

    # Zapis samych None też czyści (i nie wywala się, gdy nic nie ma).
    save_uploads(None, None)
    assert has_saved_upload() is False


def test_corrupt_manifest_is_ignored(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path)

    save_uploads(StoredUpload(b"x", "a.xlsx"))
    (tmp_path / "last_upload" / "manifest.json").write_text("{ nie-json", encoding="utf-8")

    assert has_saved_upload() is False
    assert load_uploads() == ([], False)


def test_legacy_manifest_is_readable(tmp_path, monkeypatch):
    """Stary manifest (sloty primary/secondary) nadal się wczytuje."""
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path)

    directory = tmp_path / "last_upload"
    directory.mkdir(parents=True)
    (directory / "primary.bin").write_bytes(b"pln-old")
    (directory / "secondary.bin").write_bytes(b"eur-old")
    (directory / "manifest.json").write_text(
        '{"saved_at": "2025-01-01T00:00:00+00:00", "multi": true, "files": ['
        '{"slot": "primary", "name": "pln.xlsx", "stored": "primary.bin"},'
        '{"slot": "secondary", "name": "eur.xlsx", "stored": "secondary.bin"}]}',
        encoding="utf-8",
    )

    uploads, multi = load_uploads()
    assert multi is True
    assert [u.name for u in uploads] == ["pln.xlsx", "eur.xlsx"]
    assert [u.getvalue() for u in uploads] == [b"pln-old", b"eur-old"]
