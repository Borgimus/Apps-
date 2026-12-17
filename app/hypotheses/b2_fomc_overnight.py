"""Scheduled FOMC overnight returns and calendar-matched controls."""
import csv
from datetime import date, timedelta
from hashlib import sha256
from statistics import mean

from app.research.replay.costs import net_bps
from app.research.replay.stats import split_statistics, yearly_concentration
from .b1_overnight_drift import paired_windows

START, END = date(2010, 1, 1), date(2026, 1, 1)
CALENDAR_SHA256 = "e65cd4deb0b1ead7f87b1cee6061a0f520ffc781fa3042452e10e8cfc2d0428f"
COSTS = (5, 10, 20)


def event_dates(root):
    raw = (root / "evaluation/hypotheses/B2/fomc_dates.csv").read_bytes()
    if sha256(raw).hexdigest() != CALENDAR_SHA256:
        raise ValueError("B2 FOMC calendar differs from preregistration")
    return tuple(date.fromisoformat(row["date"]) for row in csv.DictReader(raw.decode("ascii").splitlines()))


def match_events(rows, events):
    days = sorted(rows)
    prior = dict(zip(days[1:], days))
    event_set, used = set(events), set()
    matches, missing, unmatched = {}, [], []
    for event in sorted(events):
        if event not in prior:
            missing.append(event.isoformat())
            continue
        duration = event - prior[event]
        for offset in (7, 14):
            control = event - timedelta(days=offset)
            if (control in prior and control not in event_set and control not in used
                    and control - prior[control] == duration):
                matches[event] = control
                used.add(control)
                break
        else:
            unmatched.append(event.isoformat())
    return matches, missing, unmatched


def screen(panel, *, events):
    rows = panel["SPY"]
    matches, missing, unmatched = match_events(rows, events)
    coverage = {"scheduled_events": len(events), "unmatched_events": unmatched,
                "matched_dates": {event.isoformat(): control.isoformat() for event, control in matches.items()},
                "unresolved": missing, "calendar_sha256": CALENDAR_SHA256, "independence_unit": "event"}
    if missing or not matches:
        return {**coverage, "status": "blocked", "reason": "Scheduled event or control prices incomplete",
                "checks": {"selected_prices_resolved": False}, "primary": None}

    overnight, _ = paired_windows(rows)
    candidate = {event: net_bps(overnight[event], 10) for event in matches}
    control = {event: net_bps(overnight[comparison], 10) for event, comparison in matches.items()}
    stats = split_statistics(candidate, control, events, paired=True, lag=6)
    yearly, concentration = yearly_concentration(candidate, control, paired=True)
    scenarios = {}
    for cost in COSTS:
        scenarios[str(cost)] = {"paired_events": len(matches), "mean_net_bps": {
            "B2": mean(net_bps(overnight[event], cost) for event in matches),
            "ordinary_overnight": mean(net_bps(overnight[day], cost) for day in matches.values())}}
    checks = {"100_independent_candidate_days": len(matches) >= 100,
              "history_at_least_five_years": (max(rows) - min(rows)).days >= 5 * 365,
              "primary_t_at_least_three": (stats["all"]["t"] or 0) >= 3,
              "positive_net_10_bps": mean(candidate.values()) > 0,
              "nonnegative_net_20_bps": scenarios["20"]["mean_net_bps"]["B2"] >= 0,
              "positive_temporal_splits": all((stats[k]["mean_bps"] or 0) > 0
                                              for k in ("first_half", "second_half", "holdout")),
              "year_contribution_at_most_40_percent": concentration is not None and concentration <= .4,
              "selected_prices_resolved": True}
    passed = all(checks.values())
    return {**coverage, "status": "passed_phase1" if passed else "killed", "primary": stats["all"],
            "reason": "Event screening gates passed" if passed else "Event screening gates failed",
            "stats": stats, "checks": checks, "scenarios": scenarios,
            "annual_incremental_bps": yearly, "annual_max_contribution": concentration}
