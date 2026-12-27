"""Everything the tool does with its database: load sales, make lists, take answers, learn."""

from __future__ import annotations

import csv
import hashlib
import secrets
from collections.abc import Iterable
from datetime import date, datetime, timedelta
from functools import lru_cache
from importlib.resources import files
from typing import Any, NamedTuple

import numpy as np
import psycopg

from . import learner
from .clues import HISTORY, Floats, Ints, clues

OPEN, CLOSE = 6, 24  # the hours whose sales count
Connection = psycopg.Connection[tuple[Any, ...]]


def connect(url: str) -> Connection:
    return psycopg.connect(url, autocommit=True)


def create_tables(db: Connection) -> None:
    db.execute(files(__package__).joinpath("schema.sql").read_text())


def load_sales(db: Connection, lines: Iterable[str]) -> int:
    """Add sales from CSV: shop, item, day, hour, quantity. Loading a file twice is safe."""
    with db.transaction():
        db.execute(
            "CREATE TEMP TABLE incoming (shop text, item text, day date, hour smallint,"
            " quantity real) ON COMMIT DROP"
        )
        with db.cursor().copy("COPY incoming FROM STDIN") as copy:
            for row in csv.DictReader(lines):
                copy.write_row([row[c] for c in ("shop", "item", "day", "hour", "quantity")])
        for table, column in (("shops", "shop"), ("items", "item")):
            db.execute(
                f"INSERT INTO {table} (name) SELECT DISTINCT {column} FROM incoming"
                " ORDER BY 1 ON CONFLICT DO NOTHING"
            )
        db.execute(
            "INSERT INTO shelves (shop_id, item_id) SELECT DISTINCT s.id, i.id FROM incoming n"
            " JOIN shops s ON s.name = n.shop JOIN items i ON i.name = n.item"
            " ORDER BY 1, 2 ON CONFLICT DO NOTHING"
        )
        return db.execute(
            "INSERT INTO sales SELECT n.day, h.id, n.hour, sum(n.quantity) FROM incoming n"
            " JOIN shops s ON s.name = n.shop JOIN items i ON i.name = n.item"
            " JOIN shelves h ON h.shop_id = s.id AND h.item_id = i.id"
            " WHERE n.quantity > 0 GROUP BY 1, 2, 3"
            " ON CONFLICT (day, shelf_id, hour) DO UPDATE SET quantity = excluded.quantity"
        ).rowcount


def _sales(db: Connection, day: date, hour: int, shelf: Ints) -> Floats:
    """Sales as shelves x days x hours, up to this hour of this day."""
    grid = np.zeros((len(shelf), HISTORY + 1, CLOSE - OPEN), np.float32)
    rows = db.execute(
        "SELECT shelf_id, day - %(first)s::date, hour, quantity FROM sales"
        " WHERE day >= %(first)s AND (day < %(day)s OR day = %(day)s AND hour < %(hour)s)"
        " AND hour >= %(open)s AND hour < %(close)s",
        {
            "first": day - timedelta(HISTORY),
            "day": day,
            "hour": hour,
            "open": OPEN,
            "close": CLOSE,
        },
    ).fetchall()
    if rows:
        of, ago, at, quantity = zip(*rows, strict=True)
        grid[np.searchsorted(shelf, of), ago, np.array(at) - OPEN] = quantity
    return grid


def _memory(db: Connection, day: date, shelf: Ints) -> Floats:
    found, checks = np.zeros(len(shelf)), np.zeros(len(shelf))
    since = np.full(len(shelf), float(learner.LONG_AGO))
    for one, times, empty, ago in db.execute(
        "SELECT shelf_id, count(*), count(*) FILTER (WHERE empty), %s::date - max(day)"
        " FROM checks WHERE empty IS NOT NULL AND day < %s GROUP BY 1",
        (day, day),
    ):
        at = np.searchsorted(shelf, one)
        found[at], checks[at], since[at] = empty, times, ago
    return learner.memory(found, checks, since)


def explain(x: Floats, hour: int) -> str:
    """Say in plain words why a shelf is on the list."""
    c = dict(zip(learner.NAMES, x.tolist(), strict=True))
    sold = round(c["pace"] * (c["expected"] + 1) - 1)
    times = "less than once" if c["expected"] < 1 else f"about {count(round(c['expected']))}"
    said = f"Usually sold {times} by {clock(hour)}. "
    if sold:
        said += f"Sold {count(sold)} today"
        quiet = round(c["quiet_hours"])
        said += f", but not since {clock(hour - quiet)}." if quiet else "."
    else:
        said += "Not once today."
    if c["checks_before"]:
        past = round(c["found_empty_before"] * (c["checks_before"] + 2) - 0.6)
        said += f" Empty on {past} of {round(c['checks_before'])} earlier checks."
    return said


def count(times: int) -> str:
    return {1: "once", 2: "twice"}.get(times, f"{times} times")


def clock(hour: int) -> str:
    return f"{(hour - 1) % 12 + 1} {'am' if hour % 24 < 12 else 'pm'}"


@lru_cache(maxsize=4)
def _rebuild(url: str, model_id: int) -> Any:
    with connect(url) as db:
        x, empty, _ = _answers(db, model_id)
        row = db.execute("SELECT day, made_at FROM models WHERE id = %s", (model_id,)).fetchone()
        assert row is not None
        return learner.fit(x, empty, _evenings(db, *row))


def _answers(db: Connection, model_id: int | None = None) -> tuple[Floats, Ints, list[date]]:
    """The answers so far, or those a model learned from."""
    rows = db.execute(
        "SELECT clues, empty, day FROM checks WHERE empty IS NOT NULL"
        " AND cardinality(clues) = %(n)s AND (%(m)s::int IS NULL"  # other versions had other clues
        " OR answered_at <= (SELECT made_at FROM models WHERE id = %(m)s)) ORDER BY id",
        {"m": model_id, "n": len(learner.NAMES)},
    ).fetchall()
    x = np.array([r[0] for r in rows], float).reshape(-1, len(learner.NAMES))
    return x, np.array([r[1] for r in rows], int), [r[2] for r in rows]


def _evenings(db: Connection, last: date, made_at: datetime | None = None) -> learner.Evenings:
    """The evenings up to this day, or those a model learned from."""
    rows = db.execute(
        "SELECT clues, maybe FROM evenings"
        " WHERE day > %(last)s::date - %(days)s AND day <= %(last)s"
        " AND cardinality(clues) = %(n)s AND made_at <= coalesce(%(made)s::timestamptz, 'infinity')"
        " ORDER BY day, shelf_id",
        {"last": last, "days": learner.EVENINGS, "n": len(learner.NAMES), "made": made_at},
    ).fetchall()
    x = np.array([r[0] for r in rows], float).reshape(-1, len(learner.NAMES))
    return learner.Evenings(x, np.array([r[1] for r in rows], float))


def save_evenings(db: Connection, day: date, hour: int) -> int:
    """Learn from the evenings before this day: which shelves sold again after this hour?"""
    row = db.execute("SELECT min(day) FROM sales").fetchone()
    if row is None or row[0] is None:
        return 0
    first = max(day - timedelta(learner.EVENINGS), row[0] + timedelta(HISTORY))
    done = {r[0] for r in db.execute("SELECT DISTINCT day FROM evenings WHERE day >= %s", (first,))}
    saved = 0
    for number in range((day - first).days):
        evening = first + timedelta(number)
        view = None if evening in done else look(db, evening, hour)
        if view is None:
            continue
        later: dict[int, int] = dict(
            db.execute(
                "SELECT shelf_id, count(*) FROM sales WHERE day = %s AND hour >= %s AND hour < %s"
                " GROUP BY 1",
                (evening, max(hour, OPEN), CLOSE),
            ).fetchall()
        )
        sold = np.array([later.get(s, 0) for s in view.shelf.tolist()])
        checked = db.execute("SELECT shelf_id FROM checks WHERE day = %s", (evening,)).fetchall()
        # A shop with no evening sales at all was closed, or its sales are not loaded yet.
        open_shops = np.unique(view.shop_id[sold > 0])
        good = np.isin(view.shop_id, open_shops) & ~np.isin(view.shelf, [r[0] for r in checked])
        rows = np.flatnonzero(good)
        rows = rows[learner.remember(len(rows), evening.toordinal())]
        maybe = learner.hindsight(view.to_come, sold)
        with db.transaction():
            db.cursor().executemany(
                "INSERT INTO evenings (day, shelf_id, clues, maybe) VALUES (%s, %s, %s, %s)"
                " ON CONFLICT DO NOTHING",
                [(evening, int(view.shelf[i]), view.x[i].tolist(), float(maybe[i])) for i in rows],
            )
        saved += len(rows)
    return saved


def _live(db: Connection) -> tuple[int | None, Any | None, date | None]:
    # A model from a version with other clues cannot be used.
    row = db.execute(
        "SELECT id, day FROM models WHERE live AND clues = %s ORDER BY id DESC LIMIT 1",
        (len(learner.NAMES),),
    ).fetchone()
    if row is None:
        return None, None, None
    return row[0], _rebuild(_url(db), row[0]), row[1]


def _url(db: Connection) -> str:
    info = db.info
    return psycopg.conninfo.make_conninfo(info.dsn, password=info.password or None)


class View(NamedTuple):
    """Every shelf on sale at one moment, in order of shop."""

    shelf: Ints
    shop_id: Ints
    x: Floats
    to_come: Floats


def look(db: Connection, day: date, hour: int) -> View | None:
    if not OPEN < hour <= CLOSE:
        raise ValueError(f"the hour must be from {OPEN + 1} to {CLOSE}")
    # A shelf that has not sold for the whole period is not for sale any more.
    rows = db.execute(
        "SELECT h.id, h.shop_id, h.item_id FROM shelves h WHERE EXISTS (SELECT FROM sales s"
        " WHERE s.shelf_id = h.id AND s.day >= %s AND s.day < %s) ORDER BY h.id",
        (day - timedelta(HISTORY), day),
    ).fetchall()
    if not rows:
        return None
    shelf, shop_id, item_id = np.array(rows).T
    shop, item = (np.unique(i, return_inverse=True)[1] for i in (shop_id, item_id))
    grid = _sales(db, day, hour, shelf)
    x, to_come = clues(grid[:, :-1], grid[:, -1, : hour - OPEN], shop, item)
    return View(shelf, shop_id, np.column_stack([x, _memory(db, day, shelf)]), to_come)


def make_lists(db: Connection, day: date, hour: int) -> int:
    """Choose the shelves to check in every shop. A list that already exists is left alone."""
    view = look(db, day, hour)
    if view is None:
        return 0
    model_id, model, _ = _live(db)
    chance = learner.chance_empty(model, view.x)
    chosen = learner.pick(learner.priority(chance, view.to_come), view.shop_id)
    shop = view.shop_id[chosen]
    place = np.arange(len(chosen)) - np.searchsorted(shop, shop) + 1
    with db.transaction():
        db.execute("SELECT pg_advisory_xact_lock(5)")  # one list maker at a time
        done = db.execute(
            "SELECT DISTINCT h.shop_id FROM checks c JOIN shelves h ON h.id = c.shelf_id"
            " WHERE c.day = %s",
            (day,),
        ).fetchall()
        new = [
            (
                *(day, hour, int(view.shelf[i]), int(p), model_id, float(chance[i])),
                *(view.x[i].tolist(), explain(view.x[i], hour)),
            )
            for i, p in zip(chosen, place, strict=True)
            if (view.shop_id[i],) not in done
        ]
        db.cursor().executemany(
            "INSERT INTO checks (day, hour, shelf_id, place, model_id, chance, clues, reason)"
            " VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            new,
        )
    return len(new)


def answer(db: Connection, check_id: int, empty: bool, shop_id: int | None = None) -> bool:
    """Save what staff found. With `shop_id`, only that shop's checks can be answered.

    A corrected answer keeps its first time, so models that learned from it still do.
    """
    return bool(
        db.execute(
            "UPDATE checks c SET empty = %s, answered_at = coalesce(answered_at, clock_timestamp())"
            " FROM shelves h"
            " WHERE c.id = %s AND h.id = c.shelf_id AND (%s::int IS NULL OR h.shop_id = %s)",
            (empty, check_id, shop_id, shop_id),
        ).rowcount
    )


def learn(db: Connection, day: date, hour: int) -> learner.Trial | None:
    """Train on every answer, and on the evenings before this day.

    The first model needs no answers. Later ones go live unless clearly worse than the live one.
    """
    save_evenings(db, day, hour)
    x, empty, days = _answers(db)
    _, live, trained = _live(db)
    early = len(set(days)) < learner.FIRST_DAYS
    if live is None and early:
        yesterday = day - timedelta(1)
        maybe = _evenings(db, yesterday).maybe
        if (maybe > 0).any() and (maybe < 1).any():
            db.execute(
                "INSERT INTO models (day, answers, live, clues) VALUES (%s, %s, true, %s)",
                (yesterday, len(days), len(learner.NAMES)),
            )
    if early:
        return None
    first = min(days) - timedelta(1)
    number = np.array([(d - first).days for d in days])
    since = (trained - first).days if trained else 0
    trial = learner.try_out(live, x, empty, number, since, _evenings(db, max(days)))
    if trial:
        db.execute(
            "INSERT INTO models (day, answers, new_score, live_score, live, clues)"
            " VALUES (%s, %s, %s, %s, %s, %s)",
            (max(days), len(days), trial.new, trial.live, trial.passed, len(learner.NAMES)),
        )
    return trial


def add_user(db: Connection, role: str, shop: str | None = None) -> str:
    """Create a sign-in code. Only its hash is kept, so it is shown once."""
    code = secrets.token_hex(8)
    db.execute(
        "INSERT INTO users SELECT %s, %s, (SELECT id FROM shops WHERE name = %s)",
        (hash_code(code), role, shop),
    )
    return code


def hash_code(code: str) -> bytes:
    # The codes are 64 random bits, so a plain hash cannot be guessed back.
    return hashlib.sha256(code.encode()).digest()
