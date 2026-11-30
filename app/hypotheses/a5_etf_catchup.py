"""QQQ catch-up after an unusually weak open relative to SPY."""
from collections import Counter
from datetime import time
from itertools import chain
from math import sqrt
from statistics import mean

from app.research.equity_observer import ET, INTERVAL
from app.research.replay.controls import substitute
from app.research.replay.engine import HypothesisSignal
from .sector import session_start

SYMBOLS = ("SPY", "QQQ")


def opening_returns(day, bars):
    start = session_start(day)
    starts = tuple(start + INTERVAL * i for i in range(6))
    index = {symbol: {} for symbol in SYMBOLS}
    for bar in bars:
        if bar.symbol in index and bar.start in starts:
            index[bar.symbol][bar.start] = bar
    if any(len(prices) != len(starts) for prices in index.values()):
        return None
    return tuple(index[symbol][starts[-1]].close / index[symbol][start].open - 1 for symbol in SYMBOLS)


def fit_opening_returns(prior):
    pairs = [pair for session in prior[-20:]
             if (pair := opening_returns(session.day, session.current())) is not None]
    if len(pairs) < 15:
        return None
    spy, qqq = zip(*pairs)
    spy_mean, qqq_mean = mean(spy), mean(qqq)
    variance = sum((x - spy_mean) ** 2 for x in spy)
    if variance == 0:
        return None
    beta = sum((x - spy_mean) * (y - qqq_mean) for x, y in pairs) / variance
    alpha = qqq_mean - beta * spy_mean
    sigma = sqrt(sum((y - alpha - beta * x) ** 2 for x, y in pairs) / (len(pairs) - 2))
    return (alpha, beta, sigma) if sigma else None


class ETFCatchup:
    id = "A5"
    control = "spy_on_signal"
    paired = True
    symbols = SYMBOLS

    def __init__(self):
        self.coverage = Counter()
        self._active = None

    def prepare(self, prior):
        self._active = CatchupDay(self, fit_opening_returns(prior))
        return self._active

    def finish(self, _signals):
        self.coverage[self._active.status] += 1


class CatchupDay:
    def __init__(self, rule, fit):
        self.rule = rule
        self.fit = fit
        self.status = "missing_opening_inputs" if fit is not None else "unavailable_fit"

    def __call__(self, view):
        if self.status != "missing_opening_inputs" or not time(10) <= view.at.astimezone(ET).time() <= time(10, 5):
            return
        current = opening_returns(view.day, chain.from_iterable(view.bars(symbol) for symbol in SYMBOLS))
        if current is None:
            return
        spy, qqq = current
        alpha, beta, sigma = self.fit
        score = (qqq - alpha - beta * spy) / sigma
        self.status = "candidate" if score <= -1.5 else "no_signal"
        if self.status == "candidate":
            signal = HypothesisSignal(self.rule.id, "QQQ", view.at,
                                      features={"spy_open_return": spy, "qqq_open_return": qqq,
                                                "alpha": alpha, "beta": beta, "residual_z": score})
            yield signal
            yield substitute(signal, self.rule.control, symbol="SPY")
