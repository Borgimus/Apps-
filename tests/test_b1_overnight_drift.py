from datetime import date

import pytest

from app.hypotheses.b1_overnight_drift import paired_windows
from app.research.history.daily import daily_closes, daily_open_close


def test_b1_uses_previous_session_close_and_pairs_by_exit_date():
    friday, monday, tuesday = (date(2026, 10, day) for day in (23, 26, 27))
    overnight, daytime = paired_windows({tuesday: (102, 107), friday: (100, 105), monday: (106, 104)})
    assert list(overnight) == list(daytime) == [monday, tuesday]
    assert overnight[monday] == pytest.approx((106 / 105 - 1) * 10_000)
    assert daytime[monday] == pytest.approx((104 / 106 - 1) * 10_000)
    assert overnight[tuesday] == pytest.approx((102 / 104 - 1) * 10_000)


def test_adjusted_daily_open_close_cache_preserves_the_separate_close_cache(tmp_path):
    start, end = date(2026, 10, 26), date(2026, 10, 28)
    def closes(symbol, start, end, *, adjusted):
        assert adjusted
        return {"2026-10-26": 104.0}

    def open_close(symbol, start, end):
        return {"2026-10-26": (106.0, 104.0)}

    def unexpected_source(*args):
        pytest.fail("The second request must use the adjusted open/close cache")

    assert daily_closes(["SPY"], start, end, tmp_path, downloader=closes) == {"SPY": {start: 104.0}}
    expected = {start: (106.0, 104.0)}
    assert daily_open_close("SPY", start, end, tmp_path, downloader=open_close) == expected
    assert daily_open_close("SPY", start, end, tmp_path, downloader=unexpected_source) == expected
