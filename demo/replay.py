"""Play the example chain forward: real sales in, real answers back, learning every third day.

The usual rule is given the same days, so the demo can show both side by side.
"""

from __future__ import annotations

import csv
import gzip
import os
from datetime import date, timedelta
from pathlib import Path

import numpy as np

from fiveshelves import learner, service

FIRST = date(2024, 3, 28) + timedelta(35)
LAST = date(2024, 6, 25)
HOUR = 15
EXAMPLES = Path(__file__).parent.parent / "examples"


def replay(db: service.Connection, last: date = LAST) -> None:
    service.create_tables(db)
    db.execute(
        "CREATE TABLE empty_shelves (day date, shelf_id integer, PRIMARY KEY (day, shelf_id));"
        "CREATE TABLE rule_picks (day date, shelf_id integer, place smallint, reason text,"
        " PRIMARY KEY (day, shelf_id));"
        "CREATE TABLE first_shelves (shop_id integer, place smallint, shelf_id integer,"
        " reason text, PRIMARY KEY (shop_id, place))"
    )
    with gzip.open(EXAMPLES / "sales.csv.gz", "rt", newline="") as file:
        service.load_sales(db, file)
    shelves = {
        (r[0], r[1]): r[2]
        for r in db.execute(
            "SELECT s.name, i.name, h.id FROM shelves h JOIN shops s ON s.id = h.shop_id"
            " JOIN items i ON i.id = h.item_id"
        )
    }
    with (
        gzip.open(EXAMPLES / "empty.csv.gz", "rt", newline="") as file,
        db.cursor().copy("COPY empty_shelves FROM STDIN") as copy,
    ):
        for row in csv.DictReader(file):
            if (row["shop"], row["item"]) in shelves:
                copy.write_row((row["day"], shelves[row["shop"], row["item"]]))
    db.execute("ANALYZE")
    for number in range((last - FIRST).days + 1):
        day = FIRST + timedelta(number)
        if number % learner.RETRAIN_DAYS == 0:
            service.learn(db, day, HOUR)
        view = service.look(db, day, HOUR)
        assert view is not None
        chosen = learner.pick(learner.usual_rule(view.x), view.shop_id)
        db.cursor().executemany(
            "INSERT INTO rule_picks VALUES (%s, %s, %s, %s)",
            [
                (
                    day,
                    int(view.shelf[i]),
                    n % learner.CHECKS + 1,
                    service.explain(view.x[i], HOUR),
                )
                for n, i in enumerate(chosen)
            ],
        )
        if day == FIRST:
            save_twelve(db, view)
        service.make_lists(db, day, HOUR)
        if day == last:  # left for visitors to try
            break
        db.execute(
            "UPDATE checks c SET answered_at = clock_timestamp(), empty = EXISTS (SELECT FROM"
            " empty_shelves e WHERE e.day = c.day AND e.shelf_id = c.shelf_id) WHERE c.day = %s",
            (day,),
        )


def save_twelve(db: service.Connection, view: service.View) -> None:
    """Twelve shelves per shop for visitors to choose from: the usual rule's five and seven more."""
    for shop in np.unique(view.shop_id).tolist():
        here = np.flatnonzero(view.shop_id == shop)
        by_rule = here[np.argsort(-learner.usual_rule(view.x[here]), kind="stable")]
        rng = np.random.default_rng(shop)
        chosen = rng.permutation([*by_rule[:5], *rng.choice(by_rule[5:], 7, replace=False)])
        db.cursor().executemany(
            "INSERT INTO first_shelves VALUES (%s, %s, %s, %s)",
            [
                (shop, place, int(view.shelf[i]), service.explain(view.x[i], HOUR))
                for place, i in enumerate(chosen)
            ],
        )


if __name__ == "__main__":
    with service.connect(os.environ["DATABASE_URL"]) as connection:
        replay(connection)
