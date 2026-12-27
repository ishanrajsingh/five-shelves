from datetime import date, timedelta

import pytest

from fiveshelves import service

FIRST = date(2026, 1, 1)
TODAY = FIRST + timedelta(28)


def csv(shops=2, items=8, days=60, quiet=(0,)):
    """Every item sells every hour, except that the `quiet` ones stop at 9 am from day 28 on."""
    yield "shop,item,day,hour,quantity"
    for d in range(days):
        for s in range(shops):
            for i in range(items):
                for hour in range(6, 9 if d >= 28 and i in quiet else 20):
                    if (d * 7 + s * 3 + i * 5 + hour) % 3:
                        yield f"Shop {s},Item {i},{FIRST + timedelta(d)},{hour},2"


@pytest.fixture
def chain(db):
    service.load_sales(db, csv())
    return db


def listed(db, day=TODAY):
    return db.execute(
        "SELECT c.id, s.name, i.name, c.place, c.reason FROM checks c JOIN shelves h"
        " ON h.id = c.shelf_id JOIN shops s ON s.id = h.shop_id JOIN items i ON i.id = h.item_id"
        " WHERE c.day = %s ORDER BY 2, 4",
        (day,),
    ).fetchall()


def test_loading_the_same_file_twice_changes_nothing(db):
    count = "SELECT count(*), sum(quantity) FROM sales"
    service.load_sales(db, csv(days=3))
    before = db.execute(count).fetchone()
    service.load_sales(db, csv(days=3))
    assert db.execute(count).fetchone() == before


def test_every_shop_gets_five_and_the_quiet_shelf_comes_first(chain):
    assert service.make_lists(chain, TODAY, 15) == 10
    rows = listed(chain)
    assert [r[3] for r in rows] == [1, 2, 3, 4, 5] * 2
    assert {r[2] for r in rows if r[3] == 1} == {"Item 0"}
    assert "but not since" in rows[0][4]


def test_a_list_is_made_once_a_day_and_ignores_later_sales(chain):
    service.make_lists(chain, TODAY, 15)
    before = listed(chain)
    assert service.make_lists(chain, TODAY, 15) == 0
    chain.execute("DELETE FROM checks")
    chain.execute("DELETE FROM sales WHERE day > %s OR day = %s AND hour >= 15", (TODAY, TODAY))
    service.make_lists(chain, TODAY, 15)
    assert [r[1:] for r in listed(chain)] == [r[1:] for r in before]


def test_no_list_without_sales_or_outside_opening_hours(db):
    assert service.make_lists(db, TODAY, 15) == 0
    with pytest.raises(ValueError, match="from 7 to 24"):
        service.make_lists(db, TODAY, 6)


def test_staff_can_answer_and_correct_only_their_own_shop(chain):
    service.make_lists(chain, TODAY, 15)
    check, shop = chain.execute(
        "SELECT c.id, h.shop_id FROM checks c JOIN shelves h ON h.id = c.shelf_id LIMIT 1"
    ).fetchone()
    assert not service.answer(chain, check, True, shop + 1)
    assert service.answer(chain, check, True, shop)
    assert service.answer(chain, check, False, shop)
    assert chain.execute("SELECT empty FROM checks WHERE id = %s", (check,)).fetchone() == (False,)


def play(db, days):
    """Answer truthfully: Item 0 is empty, and Item 1 is too on odd days."""
    for d in range(days):
        day = TODAY + timedelta(d)
        service.make_lists(db, day, 15)
        for check, _, item, *_ in listed(db, day):
            service.answer(db, check, item == "Item 0" or (item == "Item 1" and d % 2 == 1))


def test_it_learns_only_after_three_days_and_the_lists_use_the_model(chain):
    play(chain, 2)
    assert service.learn(chain, TODAY, 15) is None
    assert not chain.execute("SELECT FROM models").rowcount  # 28 days of sales, so no evenings yet
    play(chain, 10)
    trial = service.learn(chain, TODAY + timedelta(10), 15)
    assert trial is not None
    chain.execute("UPDATE models SET live = true")
    day = TODAY + timedelta(12)
    service.make_lists(chain, day, 15)
    model, chance = chain.execute(
        "SELECT model_id, chance FROM checks WHERE day = %s ORDER BY chance DESC LIMIT 1", (day,)
    ).fetchone()
    assert model is not None and chance > 0.8


def test_a_model_is_rebuilt_from_the_answers_it_had(chain):
    play(chain, 10)
    service.learn(chain, TODAY + timedelta(10), 15)
    chain.execute("UPDATE models SET live = true")
    before = service._answers(chain, 1)
    evenings = known_evenings(chain)
    play(chain, 14)
    service.learn(chain, TODAY + timedelta(14), 15)
    assert (known_evenings(chain).x == evenings.x).all() and len(evenings.x)
    after = service._answers(chain, 1)
    assert (before[0] == after[0]).all() and (before[1] == after[1]).all()
    assert len(service._answers(chain)[1]) > len(after[1])


def known_evenings(db):
    return service._evenings(
        db, *db.execute("SELECT day, made_at FROM models WHERE id=1").fetchone()
    )


def test_a_new_chain_learns_from_evenings_before_anyone_answers(chain):
    day = TODAY + timedelta(8)
    assert service.learn(chain, day, 12) is None
    assert chain.execute("SELECT answers, new_score, live FROM models").fetchall() == [
        (0, None, True)
    ]
    quiet, others = (
        chain.execute(
            "SELECT avg(e.maybe) FROM evenings e JOIN shelves h ON h.id = e.shelf_id"
            f" JOIN items i ON i.id = h.item_id WHERE i.name {sign} 'Item 0'"
        ).fetchone()[0]
        for sign in ("=", "<>")
    )
    assert quiet > 0.3 > 0.01 > others
    service.make_lists(chain, day, 12)
    assert {r[2] for r in listed(chain, day) if r[3] == 1} == {"Item 0"}


def test_evenings_skip_checked_shelves_and_sales_not_loaded_yet(chain):
    service.make_lists(chain, TODAY, 12)
    chain.execute("DELETE FROM sales WHERE day > %s", (TODAY,))
    assert service.save_evenings(chain, TODAY + timedelta(2), 12) == 16 - 10
    assert service.save_evenings(chain, TODAY + timedelta(2), 12) == 0


def test_an_upgrade_starts_again_from_the_evenings(chain):
    """Version 0.1 had 11 clues, and its models did not say so."""
    play(chain, 6)
    chain.execute("INSERT INTO models (day, answers, live) VALUES (%s, 60, true)", (TODAY,))
    chain.execute("UPDATE checks SET clues = clues[1:11]")
    service.create_tables(chain)
    day = TODAY + timedelta(8)
    assert service.learn(chain, day, 15) is None
    assert service.make_lists(chain, day, 15) == 10
    assert chain.execute(
        "SELECT DISTINCT model_id FROM checks WHERE day = %s", (day,)
    ).fetchall() == [(2,)]
