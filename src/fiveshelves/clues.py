"""Turn sales into clues about which shelves are empty.

Only sales are used, never the stock count, because a wrong stock count is the problem.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from numpy.typing import NDArray

Floats = NDArray[np.floating[Any]]
Ints = NDArray[np.integer[Any]]

HISTORY = 28  # days of sales the clues look back on
CLUES = (
    "missed",  # sales we expected since the last one
    "quiet_hours",  # hours since the last sale today
    "expected",  # sales expected so far today
    "pace",  # sales today against expected
    "quiet_yesterday",  # sales missed at the end of yesterday, if none today
    "daily",  # sales expected in a whole day
    "amount",  # quantity sold today against usual
    "shop_pace",  # how the rest of the shop is selling
    "often_quiet",  # share of past days with no sale in the same hours
    "of_usual_day",  # quantity sold today against a whole usual day
    "of_best_day",  # and against the best day, when the shelf may have sold out
)


def _total(group: Ints, x: Floats) -> Floats:
    """Sum the rows of each group, and give every row its group's sum."""
    size = int(group.max()) + 1
    totals = np.stack([np.bincount(group, column, size) for column in x.T], 1)
    return np.asarray(totals[group])


def _running(x: Floats) -> Floats:
    return np.asarray(np.concatenate([np.zeros((len(x), 1)), np.cumsum(x, 1)], 1))


def selling_chance(past: Floats, item: Ints) -> Floats:
    """The chance that each shelf sells in each hour, leaning on other shops when data is thin."""
    hits = (past > 0).sum(1).astype(float)
    days = past.shape[1]
    typical = _total(item, hits) / (np.bincount(item)[item][:, None] * days)
    busier = hits.sum(1) / np.maximum(typical.sum(1) * days, 1e-3)
    prior = typical * np.clip(busier, 0.1, 5)[:, None]
    return np.asarray(np.clip((hits + 7 * prior) / (days + 7), 1e-4, 0.98))


def clues(past: Floats, today: Floats, shop: Ints, item: Ints) -> tuple[Floats, Floats]:
    """Describe every shelf at this moment.

    `past` is shelves x days x hours, `today` is shelves x hours so far, and `shop` and `item`
    number each shelf's shop and item from 0. Returns the clues, and the sales each shelf would
    still make today if it were full.
    """
    rows, now = np.arange(len(past)), today.shape[1]
    chance = selling_chance(past, item)
    rate = -np.log1p(-chance)
    sold = (today > 0).astype(float)
    any_today = sold.any(1)
    since = np.where(any_today, now - np.argmax(sold[:, ::-1], 1), 0)

    rates, so_far = _running(rate), _running(sold)
    expected = _running(chance[:, :now])
    yesterday = past[:, -1] > 0
    hours = past.shape[2]
    closed = np.where(yesterday.any(1), hours - np.argmax(yesterday[:, ::-1], 1), 0)
    usual = past[:, :, :now].mean(1).sum(1)

    # Is the whole shop quiet, or only this shelf? Counted since this shelf's last sale.
    others = _running(_total(shop, sold)) - so_far
    hoped = _running(_total(shop, chance[:, :now])) - expected
    shop_pace = (others[:, -1] - others[rows, since] + 1) / (hoped[:, -1] - hoped[rows, since] + 1)
    quiet_part = np.arange(now) >= since[:, None]
    sold_then = ((past[:, :, :now] > 0) & quiet_part[:, None, :]).any(2)
    amount, amounts = today.sum(1), past.sum(2)
    found = (
        rates[:, now] - rates[rows, since],
        now - since,
        expected[:, -1],
        (so_far[:, -1] + 1) / (expected[:, -1] + 1),
        np.where(any_today, 0, rates[:, -1] - rates[rows, closed]),
        chance.sum(1),
        (amount + 0.1) / (usual + 0.1),
        shop_pace,
        1 - sold_then.mean(1),
        amount / (amounts.mean(1) + 0.1),
        amount / (amounts.max(1) + 0.1),
    )
    return np.stack(found, 1), rates[:, -1] - rates[:, now]
