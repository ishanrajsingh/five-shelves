"""The public demo: a step-by-step tour, plus the real app in look-but-don't-change mode."""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path
from typing import Any

from fastapi import HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from demo.replay import FIRST, LAST
from fiveshelves.web import Db, app

HERE = Path(__file__).parent
os.environ.setdefault("OPEN_TO_VIEWERS", "1")
app.mount("/tour", StaticFiles(directory=HERE / "tour"), name="tour")


@app.get("/", include_in_schema=False)
def tour() -> FileResponse:
    return FileResponse(HERE / "tour" / "index.html")


@app.get("/api/demo")
def story(db: Db) -> dict[str, Any]:
    """Empty shelves found per week by the tool and by the usual rule, on the same days."""
    ours, rule = (
        [
            round(100 * r[0])
            for r in db.execute(
                f"SELECT avg((e.day IS NOT NULL)::int)::float FROM {table} p"
                " LEFT JOIN empty_shelves e USING (day, shelf_id)"
                " WHERE p.day < %(first)s::date + 49"
                " GROUP BY (p.day - %(first)s::date) / 7 ORDER BY min(p.day)",
                {"first": FIRST},
            )
        ]
        for table in ("checks", "rule_picks")
    )
    shops = db.execute("SELECT id, name FROM shops ORDER BY id").fetchall()
    return {
        "first": FIRST,
        "last": LAST,
        "source": os.environ.get("SOURCE_URL", ""),
        "shops": [{"id": i, "name": n} for i, n in shops],
        "ours": ours,
        "rule": rule,
    }


def _checked(day: date, shop: int, db: Db) -> None:
    if not FIRST <= day <= LAST:
        raise HTTPException(404, "The example covers other days")
    if not db.execute("SELECT FROM shops WHERE id = %s", (shop,)).rowcount:
        raise HTTPException(404, "No such shop")


@app.get("/api/demo/lists")
def both_lists(shop: int, day: date, db: Db) -> dict[str, Any]:
    """The five shelves each method chose that day, and which were really empty."""
    _checked(day, shop, db)
    found: dict[str, Any] = {}
    for name, table in (("rule", "rule_picks"), ("ours", "checks")):
        rows = db.execute(
            f"SELECT i.name, p.reason, e.day IS NOT NULL FROM {table} p"
            " JOIN shelves h ON h.id = p.shelf_id JOIN items i ON i.id = h.item_id"
            " LEFT JOIN empty_shelves e ON e.day = p.day AND e.shelf_id = p.shelf_id"
            " WHERE p.day = %s AND h.shop_id = %s ORDER BY p.place",
            (day, shop),
        )
        found[name] = [{"item": r[0], "reason": r[1], "empty": r[2]} for r in rows]
    return found


@app.get("/api/demo/twelve")
def twelve(shop: int, db: Db) -> list[dict[str, Any]]:
    """Twelve shelves on the first day, and which were really empty."""
    _checked(FIRST, shop, db)
    rows = db.execute(
        "SELECT i.name, f.reason, e.day IS NOT NULL FROM first_shelves f"
        " JOIN shelves h ON h.id = f.shelf_id JOIN items i ON i.id = h.item_id"
        " LEFT JOIN empty_shelves e ON e.day = %s AND e.shelf_id = f.shelf_id"
        " WHERE f.shop_id = %s ORDER BY f.place",
        (FIRST, shop),
    )
    return [{"item": r[0], "reason": r[1], "empty": r[2]} for r in rows]
