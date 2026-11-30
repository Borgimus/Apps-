"""Opening-gap continuation, evaluated on completed morning bars."""
from collections import Counter
from datetime import time, timedelta

from app.research.equity_observer import ET, INTERVAL
from app.research.replay.engine import HypothesisSignal
from .sector import session_start


class OpeningGap:
    id = "A3"
    control = "near_flat_gap"
    paired = False
    symbols = ("SPY", "QQQ")

    def __init__(self):
        self.coverage = {symbol: Counter() for symbol in self.symbols}
        self._active = None

    def prepare(self, prior):
        self._active = OpeningGapDay(self, prior[-1] if prior else None)
        return self._active

    def finish(self, _signals):
        for symbol, status in self._active.status.items():
            self.coverage[symbol][status] += 1


class OpeningGapDay:
    def __init__(self, rule, prior):
        self.rule = rule
        self.prior = prior
        self.status = dict.fromkeys(rule.symbols, "missing_opening_bars")

    def __call__(self, view):
        if not time(9, 45) <= view.at.astimezone(ET).time() <= time(9, 50):
            return
        start = session_start(view.day)
        expected_prior = view.day - timedelta(days=3 if view.day.weekday() == 0 else 1)
        closes = self.prior.closing_prices if self.prior and self.prior.day == expected_prior else {}
        starts = {start + INTERVAL * i for i in range(3)}
        for symbol, status in self.status.items():
            if status != "missing_opening_bars":
                continue
            opening = [bar for bar in view.bars(symbol) if bar.start in starts]
            if len(opening) != 3:
                continue
            prior_close = closes.get(symbol)
            if prior_close is None:
                self.status[symbol] = "missing_prior_close"
                continue
            open_price = opening[0].open
            if any(bar.close < open_price for bar in opening):
                self.status[symbol] = "opening_hold_failed"
                continue
            scaled_open = 10_000 * open_price
            if scaled_open >= 10_050 * prior_close:
                arm = self.rule.id
                self.status[symbol] = "candidate"
            elif 9_990 * prior_close < scaled_open < 10_010 * prior_close:
                arm = self.rule.control
                self.status[symbol] = "control"
            else:
                self.status[symbol] = "outside_gap_bands"
                continue
            yield HypothesisSignal(arm, symbol, view.at,
                                   features={"gap_bps": 10_000 * (open_price - prior_close) / prior_close,
                                             "open_price": open_price, "prior_close": prior_close},
                                   control_of=self.rule.id if arm == self.rule.control else None)
