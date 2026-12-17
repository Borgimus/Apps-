from collections import deque
from datetime import date, datetime, time, timedelta
from pathlib import Path

import pytest

from app.hypotheses.a5_etf_catchup import ETFCatchup, fit_opening_returns
from app.research.equity_observer import ET
from app.research.replay.engine import outcome
from app.research.replay.sources import HistoricalSource, index_current
from app.research.replay.study import replay_day, study


def history_panel():
    panel = {"SPY": [], "QQQ": []}
    days = [date(2026, 10, 1) + timedelta(days=i) for i in range(30)
            if (date(2026, 10, 1) + timedelta(days=i)).weekday() < 5][:21]
    for i, day in enumerate(days):
        spy = (i - 10) * .0004
        qqq = 1.2 * spy + (-1) ** i * .0004 if i < 20 else -.012
        for symbol, move in (("SPY", spy), ("QQQ", qqq)):
            start = datetime.combine(day, time(9, 30), ET)
            for k in range(36):
                close = 100 * (1 + move) if k == 5 else 100
                panel[symbol].append({"t": (start + timedelta(minutes=5*k)).isoformat(),
                                      "open": 100, "high": max(close, 100), "low": min(close, 100),
                                      "close": close, "volume": 100})
    return panel


def test_a5_calibrates_on_prior_sessions_and_pairs_same_clock_outcomes():
    source = HistoricalSource(history_panel())
    *warmup, current = source.sessions()
    assert fit_opening_returns(warmup[:14]) is None
    alpha, beta, sigma = fit_opening_returns(warmup)
    assert alpha == pytest.approx(0.0, abs=.0001)
    assert beta == pytest.approx(1.2, abs=.02)
    assert sigma > 0
    assert fit_opening_returns(warmup) == fit_opening_returns([current, *warmup])

    candidate, control = replay_day(current, ETFCatchup(), deque(warmup, maxlen=20))
    assert (candidate.hypothesis_id, candidate.symbol) == ("A5", "QQQ")
    assert (control.hypothesis_id, control.symbol, control.control_of) == ("spy_on_signal", "SPY", "A5")
    assert candidate.decided_at == control.decided_at
    assert candidate.decided_at.astimezone(ET).time() == time(10, 1)
    assert candidate.features["residual_z"] < -1.5
    index = index_current(current)
    assert outcome(candidate, index, "30m")["gross_bps"] == pytest.approx(0)
    assert outcome(control, index, "30m")["gross_bps"] == pytest.approx(0)

    report = study(Path(__file__).resolve().parents[1], source, ETFCatchup())
    assert report["primary"]["candidate_days"] == report["primary"]["control_days"] == 1
    assert report["checks"]["primary_outcomes_resolved"]


def test_a5_skips_an_incomplete_opening_path():
    panel = history_panel()
    del panel["QQQ"][-34]
    *warmup, current = HistoricalSource(panel).sessions()
    rule = ETFCatchup()
    assert replay_day(current, rule, deque(warmup, maxlen=20)) == []
    assert rule.coverage == {"missing_opening_inputs": 1}
