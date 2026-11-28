"""How well the forecast would have done on this account's own past — the
kit's backtest under the platform's name (`amazon_ppc.ppckit.backtest`)."""

from __future__ import annotations

from amazon_ppc.ppckit import BACKTEST_MIN_DAYS as MIN_DAYS
from amazon_ppc.ppckit import BACKTEST_MIN_TESTED as MIN_TESTED
from amazon_ppc.ppckit import BACKTEST_MOVED as MOVED
from amazon_ppc.ppckit import DEFAULT_BAND
from amazon_ppc.ppckit import backtest as run

__all__ = ["DEFAULT_BAND", "MIN_DAYS", "MIN_TESTED", "MOVED", "run"]
