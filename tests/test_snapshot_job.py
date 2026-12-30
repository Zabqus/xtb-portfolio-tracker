"""Headless snapshot job — zachowanie bez sieci (jobs.snapshot_job)."""

from __future__ import annotations

import pandas as pd

import core.paths as paths
import jobs.snapshot_job as snapshot_job
from core.upload_store import StoredUpload, save_uploads
from jobs.snapshot_job import _build_consensus_df, _build_report, _resolve_currency, run


def test_run_without_upload_is_noop(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path)
    assert run() == {"ok": False, "reason": "no_upload"}


def test_build_report_merges_all_accounts(tmp_path, monkeypatch):
    # Trzy zapisane konta → parser woła się 3×, a merge dostaje 3 raporty.
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path)
    save_uploads(
        StoredUpload(b"pln", "pln.xlsx"),
        StoredUpload(b"eur", "eur.xlsx"),
        StoredUpload(b"usd", "usd.xlsx"),
        multi=True,
    )

    monkeypatch.setattr(
        snapshot_job, "parse_xtb_report", lambda uploaded, name: f"report:{name}"
    )
    captured = {}

    def _fake_merge(reports):
        captured["reports"] = list(reports)
        return "MERGED"

    monkeypatch.setattr(snapshot_job, "merge_reports", _fake_merge)

    assert _build_report() == "MERGED"
    assert captured["reports"] == ["report:pln.xlsx", "report:eur.xlsx", "report:usd.xlsx"]


def test_build_report_single_account_skips_merge(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path)
    save_uploads(StoredUpload(b"pln", "pln.xlsx"))

    monkeypatch.setattr(
        snapshot_job, "parse_xtb_report", lambda uploaded, name: f"report:{name}"
    )

    def _boom(reports):  # merge nie powinien się wołać dla jednego konta
        raise AssertionError("merge_reports nie powinien być wywołany")

    monkeypatch.setattr(snapshot_job, "merge_reports", _boom)

    assert _build_report() == "report:pln.xlsx"


def test_resolve_currency_env_override(monkeypatch):
    monkeypatch.setenv("SNAPSHOT_CURRENCY", "usd")

    class _R:
        is_merged = False
        account_labels = []
        account_currency = "PLN"

    assert _resolve_currency(_R()) == "USD"


def test_resolve_currency_defaults_to_account(monkeypatch):
    monkeypatch.delenv("SNAPSHOT_CURRENCY", raising=False)

    class _Single:
        is_merged = False
        account_labels = []
        account_currency = "EUR"

    class _Merged:
        is_merged = True
        account_labels = ["EUR", "USD"]
        account_currency = "MULTI"

    assert _resolve_currency(_Single()) == "EUR"
    # Multi-account: pierwsza z preferowanych obecnych na liście kont.
    assert _resolve_currency(_Merged()) == "EUR"


def test_build_consensus_df_skips_blank_tickers():
    # Puste / NaN / None tickery są pomijane → pusty DF, zero wywołań sieci.
    analyzed = pd.DataFrame(
        {"ticker_yahoo": ["", None, "nan"], "market_value": [0.0, 0.0, 0.0]}
    )
    df = _build_consensus_df(analyzed)
    assert df.empty
