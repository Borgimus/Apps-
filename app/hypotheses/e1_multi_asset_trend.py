"""Fixed asset sleeves, causal monthly trend signals and drift-aware turnover."""
from collections import defaultdict
from datetime import date, timedelta
from statistics import mean

from app.research.replay.stats import split_statistics, yearly_concentration
from .r1_sector_rotation import month

SYMBOLS = ("SPY", "IEF", "GLD", "DBC")
START, END = date(2007, 1, 1), date(2026, 11, 21)
ARMS = ("E1", "equal_weight")
COSTS = (5, 10, 20)
SLEEVE = 1 / len(SYMBOLS)


def observations(panel, start, end):
    calendar = defaultdict(list)
    for day in sorted(panel["SPY"]):
        if start <= day < end:
            calendar[month(day)].append(day)

    records, missing = [], []
    for formation in range(month(start) + 12, month(end - timedelta(days=1)) - 1):
        required_months = (formation - 12, formation, formation + 1, formation + 2)
        absent = [f"{m // 12:04}-{m % 12 + 1:02}" for m in required_months if m not in calendar]
        if absent:
            missing.append({"formation_month": f"{formation // 12:04}-{formation % 12 + 1:02}",
                            "missing_calendar_months": absent})
            continue
        dates = {"reference": calendar[formation - 12][-1], "formation": calendar[formation][-1],
                 "entry": calendar[formation + 1][0], "exit": calendar[formation + 2][0]}
        gaps = [{"symbol": symbol, "field": field, "date": day.isoformat()}
                for symbol in SYMBOLS for field, day in dates.items() if day not in panel[symbol]]
        if gaps:
            missing.extend(gaps)
            continue
        selected = {symbol: SLEEVE if panel[symbol][dates["formation"]] > panel[symbol][dates["reference"]]
                    else 0.0 for symbol in SYMBOLS}
        gains = {symbol: panel[symbol][dates["exit"]] / panel[symbol][dates["entry"]] - 1
                 for symbol in SYMBOLS}
        records.append((dates, selected, gains))
    return records, missing


def run_cost(records, cost_bps):
    carry = {arm: dict.fromkeys(SYMBOLS, 0.0) for arm in ARMS}
    equity = dict.fromkeys(ARMS, 1.0)
    peaks = equity.copy()
    drawdown = dict.fromkeys(ARMS, 0.0)
    benchmark = dict.fromkeys(SYMBOLS, SLEEVE)
    results = []

    for dates, selected, gains in records:
        result = {"date": dates["entry"].isoformat(), "exit_at": dates["exit"].isoformat(), "arms": {}}
        for arm, weights in zip(ARMS, (selected, benchmark)):
            turnover = sum(abs(weights[s] - carry[arm][s]) for s in SYMBOLS)
            gross_growth = 1 + sum(weights[s] * gains[s] for s in SYMBOLS)
            growth = gross_growth * (1 - cost_bps / 10_000 * turnover)
            equity[arm] *= growth
            peaks[arm] = max(peaks[arm], equity[arm])
            drawdown[arm] = max(drawdown[arm], 1 - equity[arm] / peaks[arm])
            carry[arm] = {s: weights[s] * (1 + gains[s]) / gross_growth for s in SYMBOLS}
            result["arms"][arm] = {"holdings": [s for s in SYMBOLS if weights[s]],
                                   "cash_weight": 1 - sum(weights.values()),
                                   "net_bps": (growth - 1) * 10_000, "turnover": turnover}
        results.append(result)
    return results, {arm: 100 * drawdown[arm] for arm in ARMS}


def screen(panel):
    records, missing = observations(panel, START, END)
    if missing or not records:
        return {"status": "blocked", "reason": "Required monthly prices incomplete", "primary": None,
                "checks": {"selected_prices_resolved": False}, "unresolved": missing,
                "months_with_complete_inputs": len(records), "independence_unit": "month"}

    scenarios = {}
    for cost in COSTS:
        months, drawdown = run_cost(records, cost)
        scenarios[str(cost)] = {
            "months": len(months), "max_drawdown_pct": drawdown,
            "mean_net_bps": {arm: mean(row["arms"][arm]["net_bps"] for row in months) for arm in ARMS},
            "mean_turnover": {arm: mean(row["arms"][arm]["turnover"] for row in months) for arm in ARMS},
        }
        if cost == 10:
            primary_months = months

    candidate, control = ({date.fromisoformat(row["date"]): row["arms"][arm]["net_bps"]
                           for row in primary_months} for arm in ARMS)
    stats = split_statistics(candidate, control, candidate, paired=True, lag=3)
    yearly, concentration = yearly_concentration(candidate, control, paired=True)
    checks = {"180_complete_months": len(candidate) >= 180,
              "primary_t_at_least_three": (stats["all"]["t"] or 0) >= 3,
              "positive_net_10_bps": mean(candidate.values()) > 0,
              "nonnegative_net_20_bps": scenarios["20"]["mean_net_bps"]["E1"] >= 0,
              "positive_temporal_splits": all((stats[k]["mean_bps"] or 0) > 0
                                              for k in ("first_half", "second_half", "holdout")),
              "year_contribution_at_most_40_percent": concentration is not None and concentration <= .4,
              "selected_prices_resolved": True}
    passed = all(checks.values())
    return {"status": "passed_phase1" if passed else "killed", "primary": stats["all"],
            "reason": "Monthly screening gates passed" if passed else "Monthly screening gates failed",
            "stats": stats, "checks": checks, "unresolved": missing, "independence_unit": "month",
            "annual_incremental_bps": yearly, "annual_max_contribution": concentration,
            "scenarios": scenarios, "latest_completed_holdings": primary_months[-1],
            "first_entry": primary_months[0]["date"], "last_exit": primary_months[-1]["exit_at"]}
