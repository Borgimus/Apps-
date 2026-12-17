"""Paired SPY calendar windows using close prices and observed session ordinals."""
from collections import defaultdict
from datetime import date
from statistics import mean

from app.research.replay.costs import net_bps
from app.research.replay.stats import split_statistics, yearly_concentration
from .r1_sector_rotation import month

START, END = date(1994, 1, 1), date(2026, 11, 1)
WINDOWS = {"B3": (0, 3), "mid_month": (10, 13)}
COSTS = (5, 10, 20)


def observations(closes, start, end):
    months = defaultdict(list)
    for day in sorted(closes):
        if start <= day < end:
            months[month(day)].append(day)

    records, missing = [], []
    for key in range(month(start), month(end)):
        days = months[key]
        month_start = date(key // 12, key % 12 + 1, 1)
        if len(days) < 14:
            missing.append({"month": month_start.isoformat(), "observed_sessions": len(days)})
            continue
        arms = {}
        for arm, (start_index, end_index) in WINDOWS.items():
            entry, exit_at = days[start_index], days[end_index]
            arms[arm] = {"entry": entry.isoformat(), "exit_at": exit_at.isoformat(),
                         "gross_bps": (closes[exit_at] / closes[entry] - 1) * 10_000}
        records.append({"month": month_start, "arms": arms})
    return records, missing


def drawdown_pct(returns):
    equity = peak = 1.0
    maximum = 0.0
    for result in returns:
        equity *= 1 + result / 10_000
        peak = max(peak, equity)
        maximum = max(maximum, 1 - equity / peak)
    return 100 * maximum


def screen(panel):
    records, missing = observations(panel["SPY"], START, END)
    if missing or not records:
        return {"status": "blocked", "reason": "Required monthly close coverage incomplete", "primary": None,
                "checks": {"selected_prices_resolved": False}, "unresolved": missing,
                "months_with_complete_inputs": len(records), "independence_unit": "month"}

    net, scenarios = {}, {}
    for cost in COSTS:
        arms = {arm: {row["month"]: net_bps(row["arms"][arm]["gross_bps"], cost)
                      for row in records} for arm in WINDOWS}
        net[cost] = arms
        scenarios[str(cost)] = {"months": len(records),
                                "mean_net_bps": {arm: mean(values.values()) for arm, values in arms.items()},
                                "max_window_end_drawdown_pct": {
                                    arm: drawdown_pct(values.values()) for arm, values in arms.items()}}
    candidate, control = (net[10][arm] for arm in WINDOWS)
    stats = split_statistics(candidate, control, candidate, paired=True, lag=3)
    yearly, concentration = yearly_concentration(candidate, control, paired=True)
    checks = {"180_complete_months": len(candidate) >= 180,
              "primary_t_at_least_three": (stats["all"]["t"] or 0) >= 3,
              "positive_net_10_bps": mean(candidate.values()) > 0,
              "nonnegative_net_20_bps": mean(net[20]["B3"].values()) >= 0,
              "positive_temporal_splits": all((stats[k]["mean_bps"] or 0) > 0
                                              for k in ("first_half", "second_half", "holdout")),
              "year_contribution_at_most_40_percent": concentration is not None and concentration <= .4,
              "selected_prices_resolved": True}
    passed = all(checks.values())
    return {"status": "passed_phase1" if passed else "killed", "primary": stats["all"],
            "reason": "Monthly screening gates passed" if passed else "Monthly screening gates failed",
            "stats": stats, "checks": checks, "unresolved": missing, "independence_unit": "month",
            "annual_incremental_bps": yearly, "annual_max_contribution": concentration,
            "scenarios": scenarios, "first_month": records[0]["month"].isoformat(),
            "last_month": records[-1]["month"].isoformat()}
