from datetime import date
from pathlib import Path

from app.hypotheses.b2_fomc_overnight import event_dates, match_events


def test_b2_pinned_calendar_uses_final_scheduled_meeting_dates():
    events = event_dates(Path(__file__).resolve().parents[1])
    assert len(events) == len(set(events)) == 127
    assert events[0] == date(2010, 1, 27) and events[-1] == date(2025, 12, 10)
    assert date(2017, 2, 1) in events
    assert date(2020, 3, 18) not in events
    assert date(2020, 3, 15) not in events


def test_b2_uses_the_earliest_eligible_control_and_keeps_gaps_visible():
    rows = dict.fromkeys((date.fromisoformat(x) for x in (
        "2024-05-14", "2024-05-15", "2024-05-20", "2024-05-22", "2024-05-28", "2024-05-29",
        "2024-06-04", "2024-06-05",
    )), (100.0, 101.0))
    events = (date(2024, 5, 29), date(2024, 6, 5), date(2024, 6, 12))
    matches, missing, unmatched = match_events(rows, events)
    assert matches == {date(2024, 5, 29): date(2024, 5, 15)}
    assert missing == ["2024-06-12"]
    assert unmatched == ["2024-06-05"]
