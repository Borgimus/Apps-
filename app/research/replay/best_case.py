"""Observed-extreme sensitivity checks for the S1 and S3."""
from collections import deque
from math import isclose
from statistics import mean

from .engine import outcome
from .sources import index_current
from .study import COSTS, EXITS, arm_name, daily, evaluate_primary, replay_day


def fill_extremes(candidate, control):
    rows = candidate + control
    fills = {}
    for exit_id in EXITS:
        values = [result["gross_bps"] for row in rows
                  if (result := row["outcomes"][exit_id]) is not None]
        if not values:
            raise ValueError(f"No resolved outcomes define the observed {exit_id} range")
        fills[exit_id] = {
            "candidate_fill_gross_bps": max(values), "control_fill_gross_bps": min(values),
            "candidate_filled": sum(row["outcomes"][exit_id] is None for row in candidate),
            "control_filled": sum(row["outcomes"][exit_id] is None for row in control),
        }

    def filled(arm, source):
        for row in source:
            if None not in row["outcomes"].values():
                yield row
                continue
            outcomes = {exit_id: value if value is not None else
                        {"gross_bps": fills[exit_id][f"{arm}_fill_gross_bps"]}
                        for exit_id, value in row["outcomes"].items()}
            yield {**row, "outcomes": outcomes}

    return list(filled("candidate", candidate)), list(filled("control", control)), fills


def verify_original(result, expected):
    fields = ("status", "checks", "unresolved")
    if any(result[key] != expected.get(key) for key in fields):
        raise ValueError("Sensitivity replay did not reproduce the original missing outcomes or gate results")
    actual, original = result["primary"], expected["primary"]
    if any(actual[key] != original[key] for key in ("n", "candidate_days", "control_days")):
        raise ValueError("Sensitivity replay did not reproduce the original sample sizes")
    for key in ("mean_bps", "t"):
        a, b = actual[key], original[key]
        if a != b and (a is None or b is None or not isclose(a, b, rel_tol=1e-10, abs_tol=1e-8)):
            raise ValueError(f"Sensitivity replay did not reproduce the original {key}")


def best_case(source, rule, expected, *, progress=None):
    if rule.id not in {"S1", "S3"} or expected.get("id") != rule.id or expected.get("feed") != "sip":
        raise ValueError(f"The baseline must be the original {rule.id} SIP report")
    arms = {rule.id: [], rule.control: []}
    markets, spy_days = [], []
    prior = deque(maxlen=20)
    for session in source.sessions():
        markets.append(session.day)
        index = index_current(session)
        if index.get("SPY"):
            spy_days.append(session.day)
        if progress and len(markets) % 250 == 0:
            progress(f"{rule.id} best-case: processed {len(markets)} sessions through {session.day}")
        for signal in replay_day(session, rule, prior):
            arm = arm_name(signal)
            if arm not in arms:
                continue
            outcomes = {}
            for exit_id in EXITS:
                result = outcome(signal, index, exit_id)
                outcomes[exit_id] = None if result is None else {"gross_bps": result["gross_bps"]}
            arms[arm].append({"day": signal.day, "outcomes": outcomes})

    prior.clear()
    if progress:
        progress(f"{rule.id} best-case: replayed {len(markets)} sessions, checking the original statistics")
    candidate, control = arms[rule.id], arms[rule.control]
    original = evaluate_primary(rule, candidate, control, markets, spy_days)
    verify_original(original, expected)
    if expected.get("market_days") is not None and len(markets) != expected["market_days"]:
        raise ValueError("SIP replay calendar count changed")
    filled_candidate, filled_control, fills = fill_extremes(candidate, control)
    counts = expected.get("missing_by_arm")
    if counts and (fills["30m"]["candidate_filled"] != counts.get(rule.id, 0)
                   or fills["30m"]["control_filled"] != counts.get(rule.control, 0)):
        raise ValueError("SIP arm gap counts changed")
    if progress:
        progress(f"{rule.id} best-case: original statistics matched, evaluating the hypothetical fills")
    hypothetical = evaluate_primary(rule, filled_candidate, filled_control, markets, spy_days)
    horizons = {}
    for exit_id in EXITS:
        scenarios = {}
        for cost in COSTS:
            own = mean(daily(filled_candidate, cost, exit_id).values())
            comparison = mean(daily(filled_control, cost, exit_id).values())
            scenarios[str(cost)] = {"candidate_mean_net_bps": own, "control_mean_net_bps": comparison,
                                    "incremental_mean_bps": own - comparison}
        horizons[exit_id] = {**fills[exit_id], "scenarios": scenarios}
    return {"id": rule.id, "phase": "best_case_sensitivity", "feed": "sip", "baseline_match": True,
            "baseline_code_commit": expected.get("code_commit"), "market_days": len(markets),
            "method": "Fill missing candidates with the pooled observed maximum and missing controls with the pooled observed minimum at each horizon.",
            "original": original, "best_case": hypothetical, "horizons": horizons}
