import numpy as np
import pytest

from fiveshelves import learner
from fiveshelves.clues import CLUES, clues, selling_chance
from fiveshelves.service import clock, explain


def shelves(count=6, hours=18, busy=0.5, seed=0):
    return (np.random.default_rng(seed).random((count, 28, hours)) < busy).astype(float)


def clue(x, name):
    return x[:, CLUES.index(name)]


def test_a_quiet_shelf_misses_more_sales_than_one_that_just_sold():
    today = np.ones((6, 9))
    today[0, 3:] = 0
    x, to_come = clues(shelves(), today, np.zeros(6, int), np.arange(6))
    assert clue(x, "missed")[0] > 2 and (clue(x, "missed")[1:] == 0).all()
    assert clue(x, "quiet_hours").tolist() == [6, 0, 0, 0, 0, 0]
    assert (to_come > 0).all()


def test_a_shelf_with_no_sales_today_counts_from_opening_and_looks_at_yesterday():
    past = shelves(busy=1.0)
    past[0, -1, 10:] = 0
    x, _ = clues(past, np.zeros((6, 4)), np.zeros(6, int), np.arange(6))
    assert (clue(x, "quiet_hours") == 4).all()
    assert clue(x, "quiet_yesterday")[0] > 5 and clue(x, "quiet_yesterday")[1] == 0


def test_a_quiet_shop_is_told_apart_from_a_quiet_shelf():
    today = np.zeros((12, 9))
    today[7:] = 1  # in the second shop only shelf 6 is quiet
    x, _ = clues(shelves(12), today, np.repeat([0, 1], 6), np.arange(12))
    assert clue(x, "shop_pace")[0] < 0.5 < 1 < clue(x, "shop_pace")[6]


def test_only_the_past_is_used():
    past, today = shelves(), shelves(seed=1)[:, 0]
    args = (np.zeros(6, int), np.arange(6))
    early, _ = clues(past, today[:, :5], *args)
    today[:, 5:] = 1 - today[:, 5:]
    assert (clues(past, today[:, :5], *args)[0] == early).all()


def test_an_item_with_little_history_leans_on_other_shops():
    past = shelves(4, busy=0.8)
    past[0] = 0
    past[0, -1, ::2] = 1  # new here, sold in every other hour of its only day
    alone = selling_chance(past, np.array([0, 1, 1, 1]))[0, 0]
    together = selling_chance(past, np.array([0, 0, 0, 0]))[0, 0]
    assert together > alone


def test_pick_takes_the_best_of_every_shop():
    score = np.array([0.1, 0.9, 0.5, 0.2, 0.8, 0.3])
    assert learner.pick(score, np.array([0, 0, 0, 1, 1, 1]), 2).tolist() == [1, 2, 4, 5]


def test_a_shop_with_fewer_shelves_gets_a_shorter_list():
    assert learner.pick(np.array([0.1, 0.9, 0.5]), np.array([0, 1, 1])).tolist() == [0, 1, 2]


def test_priority_prefers_the_bigger_seller_when_the_chance_is_equal():
    score = learner.priority(np.array([0.5, 0.5]), np.array([1.0, 4.0]))
    assert score[1] == pytest.approx(2 * score[0])


def answers(seed, days=12, flip=False):
    """Answers where a long silence means empty, or the opposite."""
    rng = np.random.default_rng(seed)
    x = rng.random((days * 40, len(learner.NAMES))) * 3
    empty = (x[:, 0] > 1.5) != flip
    return x, empty.astype(int), np.repeat(np.arange(1, days + 1), 40)


def test_a_better_model_passes_its_trial():
    x, empty, day = answers(0, flip=True)  # the usual rule is exactly wrong here
    trial = learner.try_out(None, x, empty, day, 6)
    assert trial and trial.passed and trial.new > 0.9 > 0.1 > trial.live


def test_a_model_trained_on_bad_answers_is_kept_out():
    x, empty, _ = answers(1)
    good = learner.fit(x, empty)
    x, empty, day = answers(2)
    old = day <= 9
    empty[old] = 1 - empty[old]
    trial = learner.try_out(good, x, empty, day, 9)
    assert trial and not trial.passed


def test_no_trial_without_enough_of_both_answers():
    x, _, day = answers(3)
    assert learner.try_out(None, x, np.zeros(len(x), int), day, 6) is None


def test_reasons_are_plain_words():
    x = dict.fromkeys(learner.NAMES, 0.0)
    x |= {"expected": 4.2, "pace": 3 / 5.2, "quiet_hours": 5}
    assert explain(np.array(list(x.values())), 15) == (
        "Usually sold about 4 times by 3 pm. Sold twice today, but not since 10 am."
    )
    x |= {"expected": 0.4, "pace": 1 / 1.4, "checks_before": 3, "found_empty_before": 2.6 / 5}
    assert explain(np.array(list(x.values())), 15) == (
        "Usually sold less than once by 3 pm. Not once today. Empty on 2 of 3 earlier checks."
    )
    assert [clock(h) for h in (7, 12, 13, 24)] == ["7 am", "12 pm", "1 pm", "12 am"]
