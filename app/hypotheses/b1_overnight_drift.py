"""Paired SPY overnight and regular-session price proxies."""
from collections import Counter
from datetime import date
from statistics import mean

from app.research.replay.costs import net_bps
from app.research.replay.stats import split_statistics, yearly_concentration
from .b3_early_month import drawdown_pct
from .r1_sector_rotation import month

START, END = date(1994, 1, 1), date(2026, 11, 1)
COSTS = (5, 10, 20)


def paired_windows(rows):
    days = sorted(rows)
    overnight, daytime = {}, {}
    for previous, current in zip(days, days[1:]):
        open_price, close_price = rows[current]
        overnight[current] = (open_price / rows[previous][1] - 1) * 10_000
        daytime[current] = (close_price / open_price - 1) * 10_000
    return overnight, daytime


def screen(panel):
    rows = panel["SPY"]
    counts = Counter(month(day) for day in rows)
    missing = [{"month": f"{key // 12:04}-{key % 12 + 1:02}", "observed_sessions": counts[key]}
               for key in range(month(START), month(END)) if counts[key] < 14]
    if missing:
        return {"status": "blocked", "reason": "Required monthly open and close coverage incomplete",
                "primary": None, "checks": {"selected_prices_resolved": False}, "unresolved": missing}

    overnight, daytime = paired_windows(rows)
    candidate = {day: net_bps(gross, 10) for day, gross in overnight.items()}
    control = {day: net_bps(gross, 10) for day, gross in daytime.items()}
    stats = split_statistics(candidate, control, overnight, paired=True, lag=6)
    yearly, concentration = yearly_concentration(candidate, control, paired=True)
    scenarios = {}
    for cost in COSTS:
        arms = {"B1": [net_bps(value, cost) for value in overnight.values()],
                "daytime": [net_bps(value, cost) for value in daytime.values()]}
        scenarios[str(cost)] = {"paired_days": len(overnight),
                                "mean_net_bps": {arm: mean(values) for arm, values in arms.items()},
                                "max_window_end_drawdown_pct": {
                                    arm: drawdown_pct(values) for arm, values in arms.items()}}
    checks = {"100_independent_candidate_days": len(candidate) >= 100,
              "history_at_least_five_years": (max(rows) - min(rows)).days >= 5 * 365,
              "primary_t_at_least_three": (stats["all"]["t"] or 0) >= 3,
              "positive_net_10_bps": mean(candidate.values()) > 0,
              "nonnegative_net_20_bps": scenarios["20"]["mean_net_bps"]["B1"] >= 0,
              "positive_temporal_splits": all((stats[k]["mean_bps"] or 0) > 0
                                              for k in ("first_half", "second_half", "holdout")),
              "year_contribution_at_most_40_percent": concentration is not None and concentration <= .4,
              "selected_prices_resolved": True}
    passed = all(checks.values())
    return {"status": "passed_phase1" if passed else "killed", "primary": stats["all"],
            "reason": "Daily screening gates passed" if passed else "Daily screening gates failed",
            "stats": stats, "checks": checks, "unresolved": missing, "independence_unit": "day",
            "first_paired_session": min(overnight).isoformat(), "last_paired_session": max(overnight).isoformat(),
            "annual_incremental_bps": yearly, "annual_max_contribution": concentration, "scenarios": scenarios}
