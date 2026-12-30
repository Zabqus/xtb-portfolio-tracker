"""Scheduler snapshotów (jobs.scheduler) — logika czasu i pętli, bez spania."""

from __future__ import annotations

from datetime import datetime

import pytest

from jobs import scheduler


def test_seconds_until_next_same_day():
    now = datetime(2026, 1, 1, 10, 0, 0)
    assert scheduler.seconds_until_next(now, 22, 0) == 12 * 3600


def test_seconds_until_next_rolls_to_tomorrow():
    now = datetime(2026, 1, 1, 23, 0, 0)
    # 22:00 już minęło → jutro o 22:00 = za 23 h.
    assert scheduler.seconds_until_next(now, 22, 0) == 23 * 3600


def test_env_int_default_and_clamp(monkeypatch):
    monkeypatch.delenv("SNAPSHOT_HOUR", raising=False)
    assert scheduler._env_int("SNAPSHOT_HOUR", 22, 0, 23) == 22

    monkeypatch.setenv("SNAPSHOT_HOUR", "99")
    assert scheduler._env_int("SNAPSHOT_HOUR", 22, 0, 23) == 23

    monkeypatch.setenv("SNAPSHOT_HOUR", "bzdura")
    assert scheduler._env_int("SNAPSHOT_HOUR", 22, 0, 23) == 22


class _Stop(Exception):
    pass


def _sleep_stopping_after(n: int):
    state = {"calls": 0}

    def _sleep(_seconds):
        state["calls"] += 1
        if state["calls"] >= n:
            raise _Stop

    return _sleep


def test_loop_runs_job_each_cycle(monkeypatch):
    monkeypatch.delenv("SNAPSHOT_RUN_AT_START", raising=False)
    runs = {"n": 0}

    def _job():
        runs["n"] += 1
        return {"ok": True}

    with pytest.raises(_Stop):
        scheduler.run_forever(
            run_job=_job,
            sleep=_sleep_stopping_after(2),  # 1 pełny cykl, potem stop
            now_fn=lambda: datetime(2026, 1, 1, 10, 0, 0),
        )
    assert runs["n"] == 1


def test_run_at_start(monkeypatch):
    monkeypatch.setenv("SNAPSHOT_RUN_AT_START", "true")
    runs = {"n": 0}

    with pytest.raises(_Stop):
        scheduler.run_forever(
            run_job=lambda: runs.__setitem__("n", runs["n"] + 1),
            sleep=_sleep_stopping_after(1),  # stop od razu przy pierwszym śnie
            now_fn=lambda: datetime(2026, 1, 1, 10, 0, 0),
        )
    assert runs["n"] == 1  # przebieg startowy mimo natychmiastowego stopu


def test_safe_run_swallows_job_error():
    def _boom():
        raise RuntimeError("padło")

    scheduler._safe_run(_boom)  # nie może rzucić
