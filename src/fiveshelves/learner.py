"""Learn which clues really mean an empty shelf.

There are two teachers. Staff answers are certain but few. Evening sales are free: a shelf that
sells again after the list was made was not empty, and one that stays quiet might have been.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, NamedTuple

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score

from .clues import CLUES, Floats, Ints

MEMORY = ("found_empty_before", "checks_before", "days_since_check")
NAMES = CLUES + MEMORY
LONG_AGO = 60  # days, used for a shelf that was never checked
CHECKS = 5  # shelves on each list
FIRST_DAYS = 3  # days of answers needed before the first model
RETRAIN_DAYS = 3
CLEARLY_WORSE = 0.05  # a new model that scores this much below the live one is blocked
FEWEST = 5  # empty and full answers needed on each side
EVENINGS = 28  # days of evening sales to learn from
PER_EVENING = 500  # shelves remembered from each evening
WORTH = 1000  # all evenings together count as much as this many answers
USUALLY_EMPTY = 0.1  # a guess at how many shelves are empty, before looking at any clue


class Evenings(NamedTuple):
    """How shelves looked when lists were made, and the chance they were empty in hindsight."""

    x: Floats
    maybe: Floats


def hindsight(to_come: Floats, sold_later: Ints) -> Floats:
    """The chance a shelf was empty, once we know whether it sold again that day.

    `to_come` is how many sales a full shelf would still have made, so staying quiet says a lot
    about a fast seller and little about a slow one.
    """
    quiet_if_full = np.exp(-to_come) * (1 - USUALLY_EMPTY)
    return np.where(sold_later > 0, 0.0, USUALLY_EMPTY / (USUALLY_EMPTY + quiet_if_full))


def remember(shelves: int, day: int) -> Ints:
    """Which shelves to remember from this evening: all, or a repeatable random part."""
    if shelves <= PER_EVENING:
        return np.arange(shelves)
    return np.sort(np.random.default_rng(day).choice(shelves, PER_EVENING, replace=False))


def memory(found: Floats, checks: Floats, days_since: Floats) -> Floats:
    """What past checks say about a shelf. A shelf with no checks counts as an average one."""
    return np.stack([(found + 0.6) / (checks + 2), checks, np.minimum(days_since, LONG_AGO)], 1)


def usual_rule(x: Floats) -> Floats:
    """The chance a shelf is empty by the usual rule: it should have sold by now."""
    return np.asarray(1 - np.exp(-x[:, 0]))


def lessons(x: Floats, empty: Ints, evenings: Evenings | None) -> tuple[Floats, Ints, Floats]:
    """Put answers and evenings together: the clues, empty or not, and how much each one counts."""
    weight = np.ones(len(empty))
    if evenings is None or not len(evenings.maybe):
        return x, empty, weight
    # A quiet shelf is entered twice, as full and as empty, each with its share of the weight.
    quiet = evenings.maybe > 0
    share = np.concatenate([1 - evenings.maybe, evenings.maybe[quiet]])
    return (
        np.concatenate([evenings.x, evenings.x[quiet], x]),
        np.concatenate([np.zeros(len(quiet), int), np.ones(quiet.sum(), int), empty]),
        np.concatenate([share * WORTH / len(quiet), weight]),
    )


def fit(x: Floats, empty: Ints, evenings: Evenings | None = None) -> Any:
    x, empty, weight = lessons(x, empty, evenings)
    model = HistGradientBoostingClassifier(
        max_iter=80,
        learning_rate=0.08,
        max_leaf_nodes=15,
        l2_regularization=1,
        early_stopping=False,
        random_state=0,
    )
    return model.fit(x, empty, sample_weight=weight)


def chance_empty(model: Any | None, x: Floats) -> Floats:
    return usual_rule(x) if model is None else np.asarray(model.predict_proba(x)[:, 1])


def priority(chance: Floats, to_come: Floats) -> Floats:
    """Rank by the chance of being empty, and give some weight to the sales still at stake."""
    return chance * np.sqrt(to_come)


def pick(score: Floats, shop: Ints, count: int = CHECKS) -> Ints:
    """The best shelves of every shop, best first, shop after shop."""
    order = np.lexsort((-score, shop))
    first = np.searchsorted(shop[order], shop[order])
    return np.asarray(order[np.arange(len(order)) - first < count])


def enough(empty: Ints) -> bool:
    return FEWEST <= int(empty.sum()) <= len(empty) - FEWEST


@dataclass(frozen=True)
class Trial:
    """How a new model did against the live one, on answers neither had seen."""

    new: float
    live: float

    @property
    def passed(self) -> bool:
        return self.new >= self.live - CLEARLY_WORSE


def try_out(
    live: Any | None,
    x: Floats,
    empty: Ints,
    day: Ints,
    since: int,
    evenings: Evenings | None = None,
) -> Trial | None:
    """Compare a new model with the live one on the answers given after day `since`.

    The live model never saw those answers. The new one is scored on each half of those days by a
    copy trained without that half. A score is how often an empty shelf is ranked above a full one.
    """
    recent = day > since
    if not enough(empty[recent]):
        return None
    guess = np.zeros(len(empty))
    days = np.unique(day[recent])
    for half in (days[::2], days[1::2]):
        part = np.isin(day, half)
        if part.any():
            if not enough(empty[~part]):
                return None
            guess[part] = chance_empty(fit(x[~part], empty[~part], evenings), x[part])
    return Trial(
        float(roc_auc_score(empty[recent], guess[recent])),
        float(roc_auc_score(empty[recent], chance_empty(live, x[recent]))),
    )
