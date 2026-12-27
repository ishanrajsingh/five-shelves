"""Replay chains of real shops day by day. A method learns only the answers to its own checks."""

import numpy as np

from fiveshelves import learner
from fiveshelves.clues import HISTORY, clues

OPEN, HOUR, FIRST, DAYS, LAST = 6, 15, 35, 90, 97  # the last week is used only to confirm
SETTLED = 21  # days after which results count as "after three weeks"
SALES = np.load("data/sales.npy", mmap_mode="r")
EMPTY = np.load("data/empty.npy", mmap_mode="r")
KEYS = np.load("data/keys.npy")


def number(x):
    return np.unique(x, return_inverse=True)[1]


STORE = number(KEYS[:, 0])
# Methods are chosen on one half of the shops with 20 or more items, and confirmed on the other.
_mixed = np.random.default_rng(2026).permutation(np.flatnonzero(np.bincount(STORE) >= 20))
CHOOSE, CONFIRM = _mixed[: len(_mixed) // 2], _mixed[len(_mixed) // 2 :]


def chains(pool, shops, count, seed=7):
    rng = np.random.default_rng(seed)
    return [rng.choice(pool, shops, replace=False) for _ in range(count)]


class Chain:
    """Clues, sales still to come, later sales and true answers for every shelf at 3 pm."""

    def __init__(self, shops, last=DAYS):
        rows = np.flatnonzero(np.isin(STORE, shops))
        self.shop, item = number(STORE[rows]), number(KEYS[rows, 1])
        sales = np.asarray(SALES[rows][:, :, OPEN:])
        self.days = [
            (
                *clues(sales[:, d - HISTORY : d], sales[:, d, : HOUR - OPEN], self.shop, item),
                (sales[:, d, HOUR - OPEN :] > 0).sum(1),
                np.asarray(EMPTY[rows, d, HOUR - 1]).astype(int),
            )
            for d in range(HISTORY, last)
        ]

    def random(self):
        return float(
            np.mean([empty for *_, empty in self.days[FIRST - HISTORY + SETTLED : DAYS - HISTORY]])
        )


def by_chance(chance, _):
    return chance


def play(
    chain,
    learn=True,
    check=True,
    memory=True,
    evenings=True,
    drop=(),
    rank=learner.priority,
    fit=learner.fit,
    wrong=0.0,
    bad_days=(),
):
    """Share of checks that found an empty shelf, and sales still to come behind them, per day."""
    rng = np.random.default_rng(0)
    n = len(chain.shop)
    found, checks, since = np.zeros(n), np.zeros(n), np.full(n, 60.0)
    seen, model, trained, result, lessons = [], None, -1, [], []
    for d, (clue, to_come, later, empty) in enumerate(chain.days, HISTORY - FIRST):
        x = np.column_stack([clue, learner.memory(found, checks, since) * memory])
        x[:, [learner.NAMES.index(name) for name in drop]] = 0
        maybe = learner.hindsight(to_come, later)
        if d < 0:  # the week before the first list
            kept = learner.remember(n, d + FIRST)
            lessons.append((x[kept], maybe[kept]))
            continue
        taught = None
        if evenings:
            parts = zip(*lessons[-learner.EVENINGS :], strict=True)
            taught = learner.Evenings(*(np.concatenate(part) for part in parts))
            if learn and d == 0:
                model = fit(x[:0], empty[:0], taught)
        if learn and d >= learner.FIRST_DAYS and d % learner.RETRAIN_DAYS == 0:
            past, said, day = (np.concatenate(part) for part in zip(*seen, strict=True))
            if learner.enough(said):
                trial = learner.try_out(model, past, said, day, trained, taught) if check else None
                if not check or (trial and trial.passed):
                    model, trained = fit(past, said, taught), d - 1
        chosen = learner.pick(rank(learner.chance_empty(model, x), to_come), chain.shop)
        truth = empty[chosen]
        said = np.where(rng.random(len(truth)) < wrong, 1 - truth, truth)
        if d in bad_days:
            said = rng.integers(0, 2, len(truth))
        result.append((truth.mean(), (truth * to_come[chosen]).mean()))
        seen.append((x[chosen], said, np.full(len(said), d)))
        kept = np.setdiff1d(np.arange(n), chosen)
        kept = kept[learner.remember(len(kept), d + FIRST)]
        lessons.append((x[kept], maybe[kept]))
        since += 1
        checks[chosen] += 1
        found[chosen] += said
        since[chosen] = 0
    return np.array(result)
