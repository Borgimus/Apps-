from datetime import date, timedelta
import json
from types import SimpleNamespace

import pytest

from app.hypotheses.morning import Breadth, Seasonality
from app.hypotheses.sector import session_start
from app.hypotheses.v1_forward import pairs, economics, settle
from app.research.replay.engine import run
from app.research.replay.sources import HistoricalSource
from app.research.replay.best_case import best_case
from scripts import research_queue as queue

DAY = date(2026, 12, 16)


def bars(day, move=1):
    return [
        dict(
            t=(session_start(day) + timedelta(minutes=i * 5)).isoformat(),
            open=100,
            high=105,
            low=95,
            close=100 + move,
            volume=100,
        )
        for i in range(36)
    ]


@pytest.mark.parametrize("count,arm", [(4, "A6"), (3, None), (2, "mixed_breadth")])
def test_breadth(count, arm):
    data = {
        s: bars(DAY, 1 if i <= count else -1) for i, s in enumerate(Breadth.symbols)
    }
    session = next(HistoricalSource(data).sessions())
    signals = run(session, Breadth())
    assert [x.hypothesis_id for x in signals] == ([arm] if arm else [])
    data["XLK"].pop(5)
    assert not run(next(HistoricalSource(data).sessions()), Breadth())


@pytest.mark.parametrize(
    "wins,arm", [(14, "A4"), (13, None), (10, "neutral_frequency")]
)
def test_same_clock_history(wins, arm):
    prior = [
        next(
            HistoricalSource(
                {"QQQ": bars(DAY - timedelta(days=20 - i), 1 if i < wins else -1)}
            ).sessions()
        )
        for i in range(20)
    ]
    today = next(HistoricalSource({"QQQ": bars(DAY)}).sessions())
    assert not run(today, Seasonality().prepare(prior[:-1]))
    assert [x.hypothesis_id for x in run(today, Seasonality().prepare(prior))] == (
        [arm] if arm else []
    )


def test_option_pair_and_expiration(tmp_path):
    at = session_start(DAY) + timedelta(minutes=15)
    legs = [
        dict(
            symbol=f"SPY261216{right}00500000",
            quote_valid=True,
            greeks_valid=True,
            feed="opra",
            quote=dict(t=at.isoformat(), bp=1),
            iv=0.2,
        )
        for right in "CP"
    ]
    cal = [{"date": str(DAY), "close": "13:00"}]
    (row,) = pairs({"records": legs}, 500.5, cal, at)
    assert economics(row, 501)["bid_less_intrinsic_and_fees_dollars"] == pytest.approx(
        98.70
    )
    (missing,) = pairs({"records": legs[:1]}, 500.5, cal, at)
    assert economics(missing, 501) is None
    (tmp_path / "x.chain.json").write_text(json.dumps(dict(pairs=[row, missing])))
    settle(
        tmp_path,
        at + timedelta(hours=5),
        lambda *a, **k: dict(bars=[dict(t=k["start"], c=501)]),
    )
    assert json.loads((tmp_path / "x.chain.results.json").read_text())["resolved"] == 1


def test_queue_isolates_errors_and_limits_retries(tmp_path, monkeypatch):
    monkeypatch.setattr(queue, "notify", lambda *a, **k: True)

    def job(key, out, cache):
        if key == "A6":
            raise ValueError("Missing cache")
        return dict(
            id=key,
            status="killed",
            primary=dict(mean_bps=-2, t=-1),
            broker_entries_enabled=False,
        )

    for _ in range(2):
        with pytest.raises(ValueError):
            queue.run(tmp_path, tmp_path, job)
    assert queue.run(tmp_path, tmp_path, job) == "A4"
    assert queue.run(tmp_path, tmp_path, job) == "S3"
    assert queue.run(tmp_path, tmp_path, job) == "S1"
    assert queue.run(tmp_path, tmp_path, job) is None


def test_wrong_sensitivity_baseline_refused():
    with pytest.raises(ValueError, match="S3 SIP"):
        best_case(None, SimpleNamespace(id="S3"), {"id": "S1", "feed": "sip"})


def test_queue_real_study_with_fixture_cache(tmp_path, monkeypatch):
    from app.research.history.bars import AlpacaHistory
    import app.hypotheses.registry as registry

    monkeypatch.setattr(registry, "verify_registration", lambda *a, **k: "c" * 40)
    monkeypatch.setattr(registry, "sha", lambda *a: "d" * 40)

    def panels(self, symbols, start, end, feed, scratch_dir):
        assert feed == "sip" and not self.authorized and scratch_dir == tmp_path
        yield {s: bars(DAY) for s in symbols}

    monkeypatch.setattr(AlpacaHistory, "morning_panels", panels)
    out = queue.execute("A6", tmp_path, tmp_path / "absent")
    assert out["status"] == "blocked" and out["primary"]["candidate_days"] == 1
    assert not out["broker_entries_enabled"] and (tmp_path / "report.json").is_file()
