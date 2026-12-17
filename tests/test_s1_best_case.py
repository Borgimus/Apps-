from datetime import date, datetime, time, timedelta
from pathlib import Path

import pytest

from app.research.equity_observer import ET
from app.research.replay.best_case import best_case, fill_extremes
from app.research.replay.engine import HypothesisSignal
from app.research.replay.sources import HistoricalSource
from app.research.replay.study import EXITS, study


def test_imputation_uses_separate_pooled_extremes_for_each_horizon():
    def row(values):
        return {"day": date(2026, 11, 20), "outcomes": {
            key: None if value is None else {"gross_bps": value} for key, value in zip(EXITS, values)}}

    candidate = [row((None, 10, -500)), row((-80, None, 20))]
    control = [row((300, -50, None)), row((None, 100, 120))]
    filled_candidate, filled_control, fills = fill_extremes(candidate, control)
    assert filled_candidate[0]["outcomes"]["30m"]["gross_bps"] == 300
    assert filled_candidate[1]["outcomes"]["60m"]["gross_bps"] == 100
    assert filled_control[1]["outcomes"]["30m"]["gross_bps"] == -80
    assert filled_control[0]["outcomes"]["12:30"]["gross_bps"] == -500
    assert fills["30m"]["candidate_filled"] == fills["30m"]["control_filled"] == 1
    assert candidate[0]["outcomes"]["30m"] is None
    assert control[0]["outcomes"]["12:30"] is None


def test_best_case_reproduces_and_preserves_the_original_study(tmp_path):
    class Rule:
        id = "S1"
        control = "ordinary_dip"
        paired = False

        def prepare(self, prior):
            return self

        def __call__(self, view):
            if view.at.astimezone(ET).time() == time(9, 36):
                return [HypothesisSignal(self.id, "QQQ", view.at),
                        HypothesisSignal(self.control, "SPY", view.at)]
            return []

    dates = (date(2016, 1, 5), date(2016, 1, 6), date(2022, 1, 7), date(2022, 1, 10))
    panel = {"SPY": [], "QQQ": []}
    for day_i, day in enumerate(dates):
        start = datetime.combine(day, time(9, 30), ET)
        for symbol, moves in (("SPY", (-2.0, 1.0, 1.5, -1.0)), ("QQQ", (1.0, -0.5, 1.0, 4.0))):
            for i in range(36):
                if i == 2 and ((day_i == 1 and symbol == "QQQ") or (day_i == 2 and symbol == "SPY")):
                    continue
                close = 100 + moves[day_i]
                panel[symbol].append({"t": (start + timedelta(minutes=i * 5)).isoformat(), "open": 100,
                                      "close": close, "high": max(close, 100), "low": min(close, 100),
                                      "volume": 100})

    source = HistoricalSource(panel)
    original = study(Path(__file__).resolve().parents[1], source, Rule(), scratch_dir=tmp_path)
    original["feed"] = "sip"
    report = best_case(source, Rule(), original)
    assert report["baseline_match"]
    assert report["original"]["primary"] == original["primary"]
    assert original["unresolved"] == 2 and original["status"] == "blocked"
    assert report["best_case"]["unresolved"] == 0
    assert report["best_case"]["primary"]["mean_bps"] > original["primary"]["mean_bps"]
    for exit_id, values in report["horizons"].items():
        assert values["candidate_filled"] == values["control_filled"] == 1, exit_id
    with pytest.raises(ValueError, match="did not reproduce"):
        best_case(source, Rule(), {**original, "unresolved": 3})
