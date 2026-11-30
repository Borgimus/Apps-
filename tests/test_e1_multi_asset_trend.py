from datetime import date

import pytest

from app.hypotheses.e1_multi_asset_trend import SYMBOLS, observations, run_cost


def prices():
    reference, formation, entry, exit_at = (date.fromisoformat(x) for x in
        ("2018-01-31", "2019-01-31", "2019-02-01", "2019-03-01"))
    dates = reference, formation, entry, exit_at
    panel = {symbol: dict(zip(dates, (100, 100, 90, 99))) for symbol in SYMBOLS}
    panel["SPY"][formation] = 101
    panel["GLD"][formation] = 99
    return panel, dates


def test_e1_uses_only_formation_prices_and_charges_drifted_turnover():
    panel, (_, _, entry, exit_at) = prices()
    records, missing = observations(panel, date(2018, 1, 1), date(2019, 4, 1))
    assert not missing
    (dates, weights, returns), = records
    assert dates["entry"] == entry and dates["exit"] == exit_at
    assert weights == {"SPY": 0.25, "IEF": 0, "GLD": 0, "DBC": 0}

    zero = dict.fromkeys(SYMBOLS, 0.0)
    second = {"entry": exit_at, "exit": date(2019, 4, 1)}
    results, _ = run_cost([(dates, weights, returns), (second, zero, zero)], 10)
    first = results[0]["arms"]
    assert first["E1"]["cash_weight"] == 0.75
    assert first["E1"]["turnover"] == 0.25
    assert first["E1"]["net_bps"] == pytest.approx((1.025 * (1 - .001 * .25) - 1) * 10_000)
    assert first["equal_weight"]["turnover"] == 1.0
    assert results[1]["arms"]["E1"]["turnover"] == pytest.approx(.25 * 1.10 / 1.025)


def test_e1_reports_missing_reference_even_for_an_unselected_sleeve():
    panel, (reference, _, _, _) = prices()
    del panel["IEF"][reference]
    records, missing = observations(panel, date(2018, 1, 1), date(2019, 4, 1))
    assert records == []
    assert missing == [{"symbol": "IEF", "field": "reference", "date": "2018-01-31"}]
