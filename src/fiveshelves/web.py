"""The web app: a list for staff and a progress page for managers."""

from __future__ import annotations

import csv
import io
import os
from collections.abc import Iterator
from pathlib import Path
from typing import Annotated, Any, NamedTuple

from fastapi import Cookie, Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import service

app = FastAPI(title="Five Shelves", docs_url="/api/docs", redoc_url=None)
PAGES = Path(__file__).parent / "pages"
SAFE = {
    "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}


class User(NamedTuple):
    role: str
    shop_id: int | None


def database() -> Iterator[service.Connection]:
    with service.connect(os.environ["DATABASE_URL"]) as db:
        yield db


Db = Annotated[service.Connection, Depends(database)]


def signed_in(db: Db, code: Annotated[str | None, Cookie()] = None) -> User:
    row = db.execute(
        "SELECT role, shop_id FROM users WHERE code_hash = %s",
        (service.hash_code(code or ""),),
    ).fetchone()
    if row:
        return User(*row)
    if os.environ.get("OPEN_TO_VIEWERS") == "1":  # the public demo: look, but change nothing
        return User("viewer", None)
    raise HTTPException(401, "Sign in first")


Me = Annotated[User, Depends(signed_in)]


def sees_all(me: Me) -> User:
    if me.role == "staff":
        raise HTTPException(403, "Only managers can see this")
    return me


@app.middleware("http")
async def headers(request: Request, call_next: Any) -> Any:
    response = await call_next(request)
    if not request.url.path.startswith("/api/docs"):
        response.headers.update(SAFE)
    return response


app.mount("/static", StaticFiles(directory=PAGES), name="static")


@app.get("/list", include_in_schema=False)
def list_page() -> FileResponse:
    return FileResponse(PAGES / "list.html")


@app.get("/manager", include_in_schema=False)
def manager_page() -> FileResponse:
    return FileResponse(PAGES / "manager.html")


@app.get("/healthz")
def health(db: Db) -> dict[str, bool]:
    db.execute("SELECT 1")
    return {"ok": True}


class SignIn(BaseModel):
    code: str


@app.post("/api/sign-in")
def sign_in(body: SignIn, request: Request, response: Response, db: Db) -> dict[str, str]:
    row = db.execute(
        "SELECT role FROM users WHERE code_hash = %s",
        (service.hash_code(body.code.strip()),),
    ).fetchone()
    if not row:
        raise HTTPException(401, "That code is not right")
    response.set_cookie(
        "code",
        body.code.strip(),
        max_age=30 * 86400,
        httponly=True,
        samesite="strict",
        secure=request.url.scheme == "https",
    )
    return {"role": row[0]}


@app.post("/api/sign-out")
def sign_out(response: Response) -> dict[str, bool]:
    response.delete_cookie("code")
    return {"ok": True}


@app.get("/api/shops")
def shops(db: Db, me: Me) -> list[dict[str, Any]]:
    rows = db.execute(
        "SELECT id, name FROM shops WHERE %s::int IS NULL OR id = %s ORDER BY id",
        (me.shop_id, me.shop_id),
    )
    return [{"id": r[0], "name": r[1]} for r in rows]


@app.get("/api/list")
def todays_list(db: Db, me: Me, shop: int | None = None) -> dict[str, Any]:
    """The newest list of a shop. Staff always get their own."""
    shop = me.shop_id or shop
    rows = db.execute(
        "SELECT c.id, c.place, i.name, c.reason, c.empty, c.day, c.hour FROM checks c"
        " JOIN shelves h ON h.id = c.shelf_id JOIN items i ON i.id = h.item_id"
        " WHERE h.shop_id = %(shop)s AND c.day = (SELECT max(day) FROM checks c2"
        " JOIN shelves h2 ON h2.id = c2.shelf_id WHERE h2.shop_id = %(shop)s) ORDER BY c.place",
        {"shop": shop},
    ).fetchall()
    keys = ("id", "place", "item", "reason", "empty")
    return {
        "day": rows[0][5] if rows else None,
        "hour": rows[0][6] if rows else None,
        "can_answer": me.role != "viewer",
        "checks": [dict(zip(keys, r, strict=False)) for r in rows],
    }


class Answer(BaseModel):
    empty: bool


@app.post("/api/checks/{check_id}")
def save_answer(check_id: int, body: Answer, db: Db, me: Me) -> dict[str, bool]:
    if me.role == "viewer":
        raise HTTPException(403, "Viewers cannot answer")
    if not service.answer(db, check_id, body.empty, me.shop_id):
        raise HTTPException(404, "No such check")
    return {"ok": True}


@app.get("/api/progress")
def progress(db: Db, _: Annotated[User, Depends(sees_all)]) -> dict[str, Any]:
    """Answers and empty shelves found, by day and by shop, and every model tried."""
    days = db.execute(
        "SELECT day, count(*), count(*) FILTER (WHERE empty) FROM checks"
        " WHERE empty IS NOT NULL GROUP BY 1 ORDER BY 1"
    )
    by_shop = db.execute(
        "SELECT s.id, s.name, count(c.empty), count(*) FILTER (WHERE c.empty),"
        " count(*) FILTER (WHERE c.empty IS NULL) FROM shops s JOIN shelves h ON h.shop_id = s.id"
        " JOIN checks c ON c.shelf_id = h.id WHERE c.day > (SELECT max(day) - 7 FROM checks)"
        " GROUP BY 1 ORDER BY 1"
    )
    often = db.execute(
        "SELECT s.name, i.name, count(*), count(*) FILTER (WHERE c.empty) FROM checks c"
        " JOIN shelves h ON h.id = c.shelf_id JOIN shops s ON s.id = h.shop_id"
        " JOIN items i ON i.id = h.item_id WHERE c.empty IS NOT NULL"
        " AND c.day > (SELECT max(day) - 28 FROM checks) GROUP BY 1, 2"
        " HAVING count(*) >= 5 AND avg(c.empty::int) >= 0.8 ORDER BY 4 DESC, 1, 2 LIMIT 10"
    )
    models = db.execute(
        "SELECT id, day, answers, new_score, live_score, live FROM models ORDER BY id DESC"
    )
    return {
        "days": [dict(zip(("day", "checks", "empty"), r, strict=True)) for r in days],
        "shops": [
            dict(zip(("id", "name", "checks", "empty", "waiting"), r, strict=True)) for r in by_shop
        ],
        "often": [dict(zip(("shop", "item", "checks", "empty"), r, strict=True)) for r in often],
        "models": [
            dict(zip(("id", "day", "answers", "new", "old", "live"), r, strict=True))
            for r in models
        ],
    }


@app.get("/api/found-empty.csv")
def found_empty(db: Db, _: Annotated[User, Depends(sees_all)]) -> Response:
    """The shelves found empty in the last week, to correct in the stock system."""
    out = io.StringIO()
    write = csv.writer(out)
    write.writerow(["day", "shop", "item"])
    # A leading =, +, - or @ would run as a formula in a spreadsheet.
    for day, *names in db.execute(
        "SELECT c.day, s.name, i.name FROM checks c JOIN shelves h ON h.id = c.shelf_id"
        " JOIN shops s ON s.id = h.shop_id JOIN items i ON i.id = h.item_id"
        " WHERE c.empty AND c.day > (SELECT max(day) - 7 FROM checks) ORDER BY 1 DESC, 2, 3"
    ):
        write.writerow([day, *("'" + n if n[0] in "=+-@\t\r" else n for n in names)])
    return Response(out.getvalue(), media_type="text/csv")
