"""Learn from shelf checks which clues really mean an empty shelf."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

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


def memory(found: Floats, checks: Floats, days_since: Floats) -> Floats:
    """What past checks say about a shelf. A shelf with no checks counts as an average one."""
    return np.stack([(found + 0.6) / (checks + 2), checks, np.minimum(days_since, LONG_AGO)], 1)


def usual_rule(x: Floats) -> Floats:
    """The chance a shelf is empty by the usual rule: it should have sold by now."""
    return np.asarray(1 - np.exp(-x[:, 0]))


def fit(x: Floats, empty: Ints) -> Any:
    model = HistGradientBoostingClassifier(
        max_iter=80,
        learning_rate=0.08,
        max_leaf_nodes=15,
        l2_regularization=1,
        early_stopping=False,
        random_state=0,
    )
    return model.fit(x, empty)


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


def try_out(live: Any | None, x: Floats, empty: Ints, day: Ints, since: int) -> Trial | None:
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
            guess[part] = chance_empty(fit(x[~part], empty[~part]), x[part])
    return Trial(
        float(roc_auc_score(empty[recent], guess[recent])),
        float(roc_auc_score(empty[recent], chance_empty(live, x[recent]))),
    )
