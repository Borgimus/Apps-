"""Independent morning screens. All clocks are NY exchange time."""
from datetime import timedelta

from app.research.replay.engine import HypothesisSignal
from .sector import session_start


class Seasonality:
    id, control, paired = "A4", "neutral_frequency", False
    symbols = ("SPY", "QQQ")

    def prepare(self, prior):
        arm = None
        wins = []
        for session in prior[-20:]:
            start = session_start(session.day) + timedelta(minutes=35)
            bars = {b.start: b for b in session.current() if b.symbol == "QQQ"}
            path = [bars.get(start + timedelta(minutes=5*i)) for i in range(6)]
            if all(path):
                wins.append(path[-1].close > path[0].open)
        if len(wins) == 20:
            if sum(wins) >= 14:
                arm = self.id
            elif 9 <= sum(wins) <= 11:
                arm = self.control

        def decide(view):
            start = session_start(view.day)
            if arm and view.at < start + timedelta(minutes=35) and any(
                b.symbol == "QQQ" and b.start == start + timedelta(minutes=25) for b in view.changed
            ):
                yield HypothesisSignal(arm, "QQQ", view.at, features={"prior_wins": sum(wins)})
        return decide


class Breadth:
    id, control, paired = "A6", "mixed_breadth", False
    symbols = ("SPY", "XLF", "XLK", "XLY", "SMH")

    def prepare(self, prior):
        return self

    def __call__(self, view):
        start = session_start(view.day)
        if not start + timedelta(minutes=30) <= view.at < start + timedelta(minutes=35):
            return
        endpoints = {s: [view.bar(s, start), view.bar(s, start + timedelta(minutes=25))]
                     for s in self.symbols}
        if not all(all(pair) for pair in endpoints.values()):
            return
        if max(b.available_at for pair in endpoints.values() for b in pair) != view.at:
            return
        up = [a.open < b.close for a, b in endpoints.values()]
        count = sum(up[1:])
        if up[0] and count in (2, 4):
            yield HypothesisSignal(self.id if count == 4 else self.control, "SPY", view.at,
                                   features={"rising_proxies": count})
