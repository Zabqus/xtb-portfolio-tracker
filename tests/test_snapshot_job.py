"""Headless snapshot job — zachowanie bez sieci (jobs.snapshot_job)."""

from __future__ import annotations

import pandas as pd

import core.paths as paths
from jobs.snapshot_job import _build_consensus_df, _resolve_currency, run


def test_run_without_upload_is_noop(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path)
    assert run() == {"ok": False, "reason": "no_upload"}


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
