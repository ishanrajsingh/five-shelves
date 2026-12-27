"""The results in docs/accuracy.md, on shops that were not used to choose the method."""

from concurrent.futures import ProcessPoolExecutor

import numpy as np
from chain import CONFIRM, DAYS, FIRST, LAST, SETTLED, Chain, by_chance, chains, play

BAD_WEEK = range(18, 25)
NEW_CLUES = ("often_quiet", "of_usual_day", "of_best_day")
ALWAYS = {
    "Usual rule": {"learn": False, "rank": by_chance},
    "Usual rule, weighing sales": {"learn": False},
    "Version 0.1": {"evenings": False, "drop": NEW_CLUES},
    "Five Shelves": {},
}
SMALL_ONLY = {
    "1 in 10 answers wrong": {"wrong": 0.1},
    "2 in 10 answers wrong": {"wrong": 0.2},
    "No safety check": {"check": False},
    "One week of random answers": {"bad_days": BAD_WEEK},
    "One week of random answers, no safety check": {"bad_days": BAD_WEEK, "check": False},
}


def one(job):
    size, shops = job
    chain = Chain(shops, LAST)
    plans = ALWAYS | (SMALL_ONLY if size == 10 else {})
    return size, chain.random(), {name: play(chain, **plan) for name, plan in plans.items()}


if __name__ == "__main__":
    jobs = [(50, s) for s in chains(CONFIRM, 50, 3)] + [(10, s) for s in chains(CONFIRM, 10, 8)]
    with ProcessPoolExecutor(4) as pool:
        results = list(pool.map(one, jobs))
    old = DAYS - FIRST
    for size in (10, 50):
        mine = [r for r in results if r[0] == size]
        print(f"\n{size} shops, {len(mine)} chains. Random: {np.mean([r[1] for r in mine]):.1%}\n")
        print("| Method | First 3 days | First 3 weeks | After | Range | Sales behind | New week |")
        print("|---|---|---|---|---|---|---|")
        for name in mine[0][2]:
            r = np.array([m[2][name] for m in mine])
            start, early = r[:, :3, 0].mean(), r[:, :SETTLED, 0].mean()
            late, week = r[:, SETTLED:old, 0].mean(1), r[:, old:, 0].mean()
            behind = r[:, SETTLED:old, 1].mean()
            print(f"| {name} | {start:.1%} | {early:.1%} | {late.mean():.1%} |", end="")
            print(f" {late.min():.0%} to {late.max():.0%} | {behind:.2f} | {week:.1%} |")
