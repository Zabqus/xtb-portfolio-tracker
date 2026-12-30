"""Headless job: zapisuje snapshot wartości portfela i konsensusów.

Działa bez Streamlita. Wczytuje ostatni zapisany eksport XTB
(``core.upload_store``), przelicza portfel i dopisuje snapshoty do plików JSON
w ``XTB_DATA_DIR``. Uruchamiany ręcznie::

    python -m jobs.snapshot_job

albo cyklicznie przez ``jobs.scheduler``. Snapshot z danego dnia jest
nadpisywany (idempotentny), więc kilka przebiegów dziennie nie szkodzi.

Waluta snapshotu: zmienna ``SNAPSHOT_CURRENCY`` (np. ``PLN``), a bez niej
waluta konta (dla multi-account pierwsza z PLN/EUR/USD/GBP).
"""

from __future__ import annotations

import logging
import os

import pandas as pd

from core.analyzer import analyze_portfolio, portfolio_summary
from core.analyst_consensus import fetch_analyst_consensus
from core.consensus_snapshots import add_consensus_snapshot
from core.multi_account import merge_reports
from core.importer import parse_xtb_report
from core.snapshots import add_snapshot
from core.upload_store import load_uploads

logger = logging.getLogger("xtb.snapshot_job")

_PREFERRED = ("PLN", "EUR", "USD", "GBP")


def _resolve_currency(report) -> str:
    """Waluta snapshotu: env SNAPSHOT_CURRENCY lub waluta konta."""
    env = os.environ.get("SNAPSHOT_CURRENCY", "").strip().upper()
    if env:
        return env
    if getattr(report, "is_merged", False) and report.account_labels:
        for ccy in _PREFERRED:
            if ccy in report.account_labels:
                return ccy
        return report.account_labels[0]
    return report.account_currency or "PLN"


def _build_report():
    """Odtwarza raport XTB z zapisanego uploadu, albo None."""
    primary, secondary, _multi = load_uploads()
    if primary is None:
        return None

    reports = []
    for uploaded in (primary, secondary):
        if uploaded is None:
            continue
        uploaded.seek(0)
        reports.append(parse_xtb_report(uploaded, uploaded.name))

    if not reports:
        return None
    return reports[0] if len(reports) == 1 else merge_reports(reports)


def _build_consensus_df(analyzed: pd.DataFrame) -> pd.DataFrame:
    """Minimalny DF konsensusu: Ticker, _rating_key, Upside %, weight_pct."""
    total_value = float(analyzed["market_value"].sum() or 0.0)
    rows: list[dict] = []
    for _, pos in analyzed.iterrows():
        raw = pos.get("ticker_yahoo")
        if raw is None or (isinstance(raw, float) and pd.isna(raw)):
            continue
        yahoo = str(raw).strip()
        if not yahoo or yahoo.lower() in ("nan", "none"):
            continue
        try:
            consensus = fetch_analyst_consensus(yahoo)
        except Exception as exc:  # pojedynczy ticker nie może wywalić całości
            logger.debug("Konsensus %s pominięty: %s", yahoo, exc)
            continue

        price = consensus.current_price or pos.get("market_price")
        target = consensus.target_mean_price
        upside = None
        if price and target and price > 0:
            upside = round((target - price) / price * 100, 1)

        market_value = float(pos.get("market_value") or 0.0)
        weight_pct = round(market_value / total_value * 100, 2) if total_value > 0 else None

        rows.append(
            {
                "Ticker": yahoo,
                "_rating_key": consensus.recommendation_key,
                "Upside %": upside,
                "weight_pct": weight_pct,
            }
        )
    return pd.DataFrame(rows)


def run() -> dict:
    """Przelicza i zapisuje snapshoty. Zwraca słownik z wynikiem."""
    report = _build_report()
    if report is None:
        logger.warning("Brak zapisanego pliku XTB — pomijam snapshoty.")
        return {"ok": False, "reason": "no_upload"}

    if report.open_positions is None or report.open_positions.empty:
        logger.warning("Brak otwartych pozycji — pomijam snapshoty.")
        return {"ok": False, "reason": "no_positions"}

    currency = _resolve_currency(report)
    analyzed = analyze_portfolio(report.open_positions, display_currency=currency)
    summary = portfolio_summary(analyzed)

    _, msg = add_snapshot(summary, currency, analyzed)
    logger.info("Portfel (%s): %s", currency, msg)
    result = {"ok": True, "currency": currency, "portfolio": msg}

    # Konsensusy wymagają sieci — błąd tu nie przerywa zapisu wartości portfela.
    try:
        consensus_df = _build_consensus_df(analyzed)
        _, cmsg = add_consensus_snapshot(consensus_df)
        logger.info("Konsensus: %s", cmsg)
        result["consensus"] = cmsg
    except Exception as exc:
        logger.warning("Konsensus pominięty: %s", exc)
        result["consensus_error"] = str(exc)

    return result


def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    result = run()
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
