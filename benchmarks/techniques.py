"""Compare ways to learn and to rank, on the half of the shops kept for choosing."""

import warnings
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from chain import CHOOSE, SETTLED, Chain, by_chance, chains, play
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import QuantileTransformer

from fiveshelves import learner
from fiveshelves.clues import CLUES

warnings.filterwarnings("ignore", category=FutureWarning)


def logistic(x, empty, evenings):
    x, empty, weight = learner.lessons(x, empty, evenings)
    spread = QuantileTransformer(n_quantiles=50, output_distribution="normal", random_state=0)
    model = make_pipeline(spread, LogisticRegression(C=0.3, max_iter=500))
    return model.fit(x, empty, logisticregression__sample_weight=weight)


def random_trees(x, empty, evenings):
    x, empty, weight = learner.lessons(x, empty, evenings)
    model = ExtraTreesClassifier(100, min_samples_leaf=5, max_features=0.5, random_state=0)
    return model.fit(x, empty, sample_weight=weight)


def full_weight(chance, to_come):
    return chance * to_come


NEW_CLUES = ("often_quiet", "of_usual_day", "of_best_day")
PLANS = {
    "Usual rule": {"learn": False, "rank": by_chance},
    "Logistic regression": {"fit": logistic, "rank": by_chance},
    "Random trees": {"fit": random_trees, "rank": by_chance},
    "Boosted trees": {"rank": by_chance},
    "Boosted trees, forgets past checks": {"rank": by_chance, "memory": False},
    "Boosted trees x square root of sales to come (chosen)": {},
    "Boosted trees x sales to come": {"rank": full_weight},
    "Chosen, without the evenings": {"evenings": False},
    "Chosen, without the three newer clues": {"drop": NEW_CLUES},
}


class KnowsEverything:
    """Trained on every shelf of 60 other shops, checked or not. No real chain could do this."""

    def __init__(self, shops):
        others = np.random.default_rng(0).choice(np.setdiff1d(CHOOSE, shops), 60, replace=False)
        days = Chain(others).days
        self.model = HistGradientBoostingClassifier(max_iter=200, early_stopping=False)
        self.model.fit(np.concatenate([d[0] for d in days]), np.concatenate([d[-1] for d in days]))

    def predict_proba(self, x):
        return self.model.predict_proba(x[:, : len(CLUES)])


def one(shops):
    chain, best = Chain(shops), KnowsEverything(shops)
    plans = PLANS | {"A model that knows everything": {"fit": lambda *_: best}}
    runs = [play(chain, check=False, **plan) for plan in plans.values()]
    return [(r[:SETTLED, 0].mean(), *r[SETTLED:].mean(0)) for r in runs]


if __name__ == "__main__":
    names = [*PLANS, "A model that knows everything"]
    with ProcessPoolExecutor(4) as pool:
        mean = np.mean(list(pool.map(one, chains(CHOOSE, 10, 8))), 0)
    print("| Method | First 3 weeks | After | Sales behind |\n|---|---|---|---|")
    for name, (early, found, behind) in zip(names, mean, strict=True):
        print(f"| {name} | {early:.1%} | {found:.1%} | {behind:.2f} |")
