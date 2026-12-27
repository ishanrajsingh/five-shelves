"""Compare ways to learn and to rank, on the half of the shops kept for choosing."""

import warnings
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from chain import CHOOSE, SETTLED, Chain, by_chance, chains, play
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import QuantileTransformer

warnings.filterwarnings("ignore", category=FutureWarning)


def logistic(x, empty):
    spread = QuantileTransformer(n_quantiles=50, output_distribution="normal", random_state=0)
    return make_pipeline(spread, LogisticRegression(C=0.3, max_iter=500)).fit(x, empty)


def random_trees(x, empty):
    return ExtraTreesClassifier(100, min_samples_leaf=5, max_features=0.5, random_state=0).fit(
        x, empty
    )


def full_weight(chance, to_come):
    return chance * to_come


PLANS = {
    "Usual rule": {"learn": False, "rank": by_chance},
    "Logistic regression": {"fit": logistic, "rank": by_chance},
    "Random trees": {"fit": random_trees, "rank": by_chance},
    "Boosted trees": {"rank": by_chance},
    "Boosted trees, forgets past checks": {"rank": by_chance, "memory": False},
    "Boosted trees x square root of sales to come (chosen)": {},
    "Boosted trees x sales to come": {"rank": full_weight},
}


def one(shops):
    chain = Chain(shops)
    return [play(chain, check=False, **plan)[SETTLED:].mean(0) for plan in PLANS.values()]


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool:
        mean = np.mean(list(pool.map(one, chains(CHOOSE, 10, 8))), 0)
    print("| Method | Checks that find an empty shelf | Sales behind |\n|---|---|---|")
    for name, (found, behind) in zip(PLANS, mean, strict=True):
        print(f"| {name} | {found:.1%} | {behind:.2f} |")
