from datetime import date, timedelta

import pytest

from app.hypotheses.b3_early_month import observations


def test_b3_pairs_the_two_fixed_three_interval_windows_by_month():
    start, end = date(2020, 1, 1), date(2020, 2, 1)
    days = [start + timedelta(days=i) for i in range((end - start).days)
            if (start + timedelta(days=i)).weekday() < 5]
    closes = dict.fromkeys(days, 100.0)
    closes.update({days[3]: 101.0, days[13]: 99.0, days[-1]: 110.0})

    (record,), missing = observations(closes, start, end)
    assert missing == []
    assert record["month"] == start
    early, middle = record["arms"]["B3"], record["arms"]["mid_month"]
    assert (early["entry"], early["exit_at"]) == (days[0].isoformat(), days[3].isoformat())
    assert (middle["entry"], middle["exit_at"]) == (days[10].isoformat(), days[13].isoformat())
    assert early["gross_bps"] == pytest.approx(100)
    assert middle["gross_bps"] == pytest.approx(-100)


def test_b3_reports_missing_months_and_short_months():
    records, missing = observations({date(2020, 1, 2): 100}, date(2020, 1, 1), date(2020, 3, 1))
    assert records == []
    assert missing == [{"month": "2020-01-01", "observed_sessions": 1},
                       {"month": "2020-02-01", "observed_sessions": 0}]
