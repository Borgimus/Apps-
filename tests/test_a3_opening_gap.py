from collections import deque
from datetime import date, datetime, time, timedelta
from pathlib import Path

import pytest

from app.hypotheses.a3_opening_gap import OpeningGap
from app.research.equity_observer import ET
from app.research.replay.engine import outcome
from app.research.replay.sources import HistoricalSource, index_current
from app.research.replay.study import replay_day, study


def bar(day, clock, opened, closed):
    return {"t": datetime.combine(day, clock, ET).isoformat(), "open": opened,
            "close": closed, "high": max(opened, closed), "low": min(opened, closed), "volume": 10}


def opening(day, opened, closes=None):
    start = datetime.combine(day, time(9, 30), ET)
    return [bar(day, (start + timedelta(minutes=i * 5)).time(), opened, close)
            for i, close in enumerate(closes if closes is not None else [opened] * 3)]


def test_a3_uses_fridays_regular_close_and_replays_the_fixed_decision_clock():
    friday, monday = date(2026, 11, 13), date(2026, 11, 16)
    panel = {"SPY": [bar(friday, time(15, 55), 100, 100), *opening(monday, 100.50)],
             "QQQ": [bar(friday, time(15, 55), 200, 200), *opening(monday, 200.05)]}
    entry = datetime.combine(monday, time(9, 50), ET)
    panel["SPY"].extend(bar(monday, (entry + timedelta(minutes=5 * i)).time(), 100.50, 101)
                        for i in range(6))
    panel["SPY"].append(bar(monday, time(15, 55), 10, 10))
    source = HistoricalSource(panel, include_regular_close=True)
    first, second = source.sessions()
    assert not first.bars
    assert second.closing_prices == {"SPY": 10}
    assert all(bar.start.astimezone(ET).time() < time(12, 30) for bar in second.bars)

    rule = OpeningGap()
    prior = deque([first], maxlen=20)
    candidate, control = replay_day(second, rule, prior)
    assert (candidate.hypothesis_id, candidate.symbol) == ("A3", "SPY")
    assert (control.hypothesis_id, control.symbol, control.control_of) == ("near_flat_gap", "QQQ", "A3")
    assert candidate.decided_at.astimezone(ET).time() == time(9, 46)
    assert candidate.features["gap_bps"] == pytest.approx(50)
    assert candidate.features["prior_close"] == 100
    index = index_current(second)
    result = outcome(candidate, index, "30m")
    assert result["entry_at"] == "2026-11-16T14:50:00+00:00"
    assert result["exit_at"] == "2026-11-16T15:20:00+00:00"
    assert outcome(control, index, "30m") is None
    assert rule.coverage == {"SPY": {"candidate": 1}, "QQQ": {"control": 1}}

    report = study(Path(__file__).resolve().parents[1], source, OpeningGap())
    assert report["market_days"] == 2
    assert report["unresolved"] == 1
    assert report["portfolio"]["standalone"]["10"]["closed_proxies"] == 1


def test_a3_rejects_stale_closes_missing_opening_bars_and_failed_holds():
    monday, tuesday, wednesday, friday = (date(2026, 11, day) for day in (16, 17, 18, 20))
    panel = {
        "SPY": [bar(monday, time(15, 55), 100, 100), *opening(tuesday, 101, [101, 100.9, 102]),
                bar(tuesday, time(15, 55), 100, 100), *opening(wednesday, 100.10),
                bar(wednesday, time(15, 55), 100, 100), *opening(friday, 101)],
        "QQQ": [bar(monday, time(12, 55), 200, 200), *opening(tuesday, 202),
                bar(tuesday, time(15, 55), 200, 200), *opening(wednesday, 202)[1:]],
    }
    rule = OpeningGap()
    prior = deque(maxlen=20)
    first, *sessions = HistoricalSource(panel, include_regular_close=True).sessions()
    prior.append(first)
    for session in sessions:
        assert replay_day(session, rule, prior) == []
    assert rule.coverage == {"SPY": {"opening_hold_failed": 1, "outside_gap_bands": 1,
                                     "missing_prior_close": 1},
                             "QQQ": {"missing_prior_close": 1, "missing_opening_bars": 2}}
