from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from fiveshelves import cli, service
from fiveshelves.web import app
from tests.test_service import TODAY, csv, play


@pytest.fixture
def chain(db):
    service.load_sales(db, csv(days=34))
    service.make_lists(db, TODAY, 15)
    return db


@pytest.fixture
def visit(url, chain, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.delenv("OPEN_TO_VIEWERS", raising=False)

    def sign_in(role=None, shop=None):
        client = TestClient(app)
        if role:
            code = service.add_user(chain, role, shop)
            assert client.post("/api/sign-in", json={"code": code}).json() == {"role": role}
        return client

    return sign_in


def test_nothing_is_shown_before_signing_in(visit):
    client = visit()
    for path in ("shops", "list", "progress", "found-empty.csv"):
        assert client.get(f"/api/{path}").status_code == 401
    assert client.post("/api/checks/1", json={"empty": True}).status_code == 401
    assert client.post("/api/sign-in", json={"code": "guess"}).status_code == 401


def test_staff_see_and_answer_only_their_own_shop(visit, chain):
    client = visit("staff", "Shop 1")
    assert [s["name"] for s in client.get("/api/shops").json()] == ["Shop 1"]
    other = chain.execute("SELECT id FROM shops WHERE name = 'Shop 0'").fetchone()[0]
    mine = client.get(f"/api/list?shop={other}").json()
    assert len(mine["checks"]) == 5 and mine["can_answer"]
    ids = {c["id"] for c in mine["checks"]}
    foreign = next(r[0] for r in chain.execute("SELECT id FROM checks") if r[0] not in ids)
    assert client.post(f"/api/checks/{foreign}", json={"empty": True}).status_code == 404
    assert client.post(f"/api/checks/{min(ids)}", json={"empty": True}).json() == {"ok": True}
    assert client.get("/api/progress").status_code == 403
    assert client.get("/api/found-empty.csv").status_code == 403


def test_managers_see_progress_and_can_download_what_was_empty(visit, chain):
    chain.execute("UPDATE items SET name = '=1+1' WHERE name = 'Item 0'")
    chain.execute("DELETE FROM checks")
    play(chain, 6)
    chain.execute(
        "UPDATE checks SET empty = true WHERE shelf_id IN (SELECT h.id FROM shelves h"
        " JOIN items i ON i.id = h.item_id WHERE i.name = '=1+1')"
    )
    client = visit("manager")
    progress = client.get("/api/progress").json()
    assert [d["checks"] for d in progress["days"]] == [10] * 6
    assert {o["item"] for o in progress["often"]} == {"=1+1"}
    assert ",'=1+1" in client.get("/api/found-empty.csv").text


def test_viewers_can_look_but_not_answer(visit, monkeypatch):
    monkeypatch.setenv("OPEN_TO_VIEWERS", "1")
    client = visit()
    assert client.get("/api/progress").status_code == 200
    assert client.post("/api/checks/1", json={"empty": True}).status_code == 403


def test_signing_out_and_page_safety(visit):
    client = visit("manager")
    for path in ("/list", "/manager", "/static/common.js"):
        response = client.get(path)
        assert response.status_code == 200
        assert "default-src 'self'" in response.headers["content-security-policy"]
    client.post("/api/sign-out")
    assert client.get("/api/progress").status_code == 401


def test_the_command_line(url, tmp_path, monkeypatch, capsys):
    def run(*args):
        monkeypatch.setattr("sys.argv", ["fiveshelves", "--database", url, *args])
        cli.main()
        return capsys.readouterr().out

    file = tmp_path / "sales.csv"
    file.write_text("\n".join(csv(days=30)))
    assert "ready" in run("init")
    assert "Loaded" in run("load", str(file))
    assert "10 shelves" in run("lists", "--day", str(TODAY))
    assert "Not enough" in run("learn", "--day", str(TODAY))
    assert "code" in run("add-user", "staff", "--shop", "Shop 0")
    for wrong in (("add-user", "staff"), ("add-user", "staff", "--shop", "Nowhere")):
        with pytest.raises(SystemExit):
            run(*wrong)


def test_the_demo_replay_and_tour(url, monkeypatch):
    from demo import replay
    from demo.app import app as demo

    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("OPEN_TO_VIEWERS", "1")
    last = replay.FIRST + timedelta(10)
    with service.connect(url) as db:
        replay.replay(db, last)
        assert db.execute("SELECT count(*) FROM models").fetchone()[0] == 4
    client = TestClient(demo)
    story = client.get("/api/demo").json()
    assert len(story["shops"]) == 10 and len(story["ours"]) == len(story["rule"]) == 2
    lists = client.get("/api/demo/lists", params={"shop": 1, "day": str(last)}).json()
    assert len(lists["ours"]) == len(lists["rule"]) == 5
    assert len(client.get("/api/demo/twelve", params={"shop": 1}).json()) == 12
    assert client.get("/api/demo/twelve", params={"shop": 99}).status_code == 404
    old = {"shop": 1, "day": str(date(2020, 1, 1))}
    assert client.get("/api/demo/lists", params=old).status_code == 404
    assert client.get("/").status_code == client.get("/tour/tour.js").status_code == 200
    today = client.get("/api/list", params={"shop": 1}).json()
    assert not today["can_answer"] and all(c["empty"] is None for c in today["checks"])
