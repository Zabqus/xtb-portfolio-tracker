"""Prosty scheduler bez zależności: raz dziennie odpala snapshot job.

Uruchamiany jako osobna usługa w kontenerze::

    python -m jobs.scheduler

Pętla liczy czas do najbliższej godziny ``SNAPSHOT_HOUR``:``SNAPSHOT_MINUTE``
(czas lokalny kontenera — ustaw ``TZ``), śpi do tego momentu i odpala
``jobs.snapshot_job.run``. Błąd pojedynczego przebiegu nie przerywa pętli.

Zmienne środowiskowe:
  SNAPSHOT_HOUR          godzina 0–23 (domyślnie 22)
  SNAPSHOT_MINUTE        minuta 0–59 (domyślnie 0)
  SNAPSHOT_RUN_AT_START  "true" → odpal raz od razu po starcie (domyślnie nie)
"""

from __future__ import annotations

import logging
import os
import time
from datetime import datetime, timedelta

from jobs import snapshot_job

logger = logging.getLogger("xtb.scheduler")

_TRUE = ("1", "true", "yes", "on")


def _env_int(name: str, default: int, low: int, high: int) -> int:
    """Liczba z env w zakresie [low, high]; błędna/brak → default."""
    try:
        value = int(os.environ.get(name, "").strip())
    except (ValueError, AttributeError):
        return default
    return max(low, min(high, value))


def _run_at_start() -> bool:
    return os.environ.get("SNAPSHOT_RUN_AT_START", "").strip().lower() in _TRUE


def seconds_until_next(now: datetime, hour: int, minute: int) -> float:
    """Sekundy od ``now`` do najbliższego ``hour:minute`` (dziś lub jutro)."""
    target = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if target <= now:
        target += timedelta(days=1)
    return (target - now).total_seconds()


def _safe_run(run_job) -> None:
    try:
        result = run_job()
        logger.info("Przebieg zakończony: %s", result)
    except Exception as exc:  # pętla musi przeżyć każdy błąd jobu
        logger.exception("Przebieg nieudany: %s", exc)


def run_forever(
    *,
    run_job=snapshot_job.run,
    sleep=time.sleep,
    now_fn=datetime.now,
) -> None:
    """Pętla schedulera. Parametry wstrzykiwane dla testów."""
    hour = _env_int("SNAPSHOT_HOUR", 22, 0, 23)
    minute = _env_int("SNAPSHOT_MINUTE", 0, 0, 59)
    logger.info("Scheduler wystartował — snapshot codziennie o %02d:%02d.", hour, minute)

    if _run_at_start():
        logger.info("SNAPSHOT_RUN_AT_START — przebieg startowy.")
        _safe_run(run_job)

    while True:
        delay = seconds_until_next(now_fn(), hour, minute)
        logger.info("Następny snapshot za %.0f s (o %02d:%02d).", delay, hour, minute)
        sleep(delay)
        _safe_run(run_job)


def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    run_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
