"""Plans, progress, transaction integrity and account isolation."""

from datetime import date, timedelta

import pytest

from database import models
from database import planning as plan

today = date.today().isoformat()
tomorrow = (date.today() + timedelta(days=1)).isoformat()


def save_dish(uid):
    plan.make_recipe(
        uid, dict(name="My bowl", items=[dict(food="Paneer", grams=100), dict(food="Apple", grams=30)])
    )
    return plan.snapshot(uid)["recipes"][0]["id"]


def schedule(uid, day=today):
    rid = save_dish(uid)
    plan.use_recipe(uid, dict(action="plan", id=rid, meal="Lunch", servings=1.5, date=day), False)
    return rid, plan.snapshot(uid)["plans"][0]["id"]


def test_plans_are_snapshots_and_logged_once(user_id):
    rid, pid = schedule(user_id)
    plan.make_recipe(user_id, dict(name="Edited", id=rid, items=[dict(food="Paneer", grams=5)]))
    plan.use_recipe(user_id, dict(action="remove", id=rid), False)
    assert not models.load_log(user_id)
    plan.use_recipe(user_id, dict(action="complete", id=pid), False)
    with pytest.raises(ValueError):
        plan.use_recipe(user_id, dict(action="complete", id=pid), False)
    rows = models.load_log(user_id)
    assert [x["quantity"] for x in rows] == [150, 45]
    assert rows[0]["calories"] == 444
    assert not plan.snapshot(user_id)["plans"]


def test_future_plan_retained_after_failed_log(user_id):
    _, pid = schedule(user_id, tomorrow)
    with pytest.raises(ValueError):
        plan.use_recipe(user_id, dict(action="complete", id=pid), False)
    assert plan.snapshot(user_id)["plans"][0]["id"] == pid
    plan.use_recipe(user_id, dict(action="discard", id=pid), False)
    assert not plan.snapshot(user_id)["plans"]
    assert not models.load_log(user_id)


def test_recipe_logging_and_source(user_id):
    rid = save_dish(user_id)
    plan.use_recipe(user_id, dict(action="log", id=rid, servings=0.5, date=today, meal="Dinner"), True)
    rows = models.load_log(user_id)
    assert rows[0]["time"] == "19:30" and rows[0]["calories"] == 148
    assert all(x["source"] == "demo" for x in rows)


def test_owner_checks(user_id, other_user_id):
    rid, pid = schedule(user_id)
    plan.track(user_id, dict(date=today, goal=2350, water=800, weight=65))
    for action, key in [("remove", rid), ("discard", pid), ("complete", pid)]:
        with pytest.raises(ValueError):
            plan.use_recipe(other_user_id, dict(action=action, id=key), False)
    assert plan.snapshot(other_user_id) == dict(days={}, water_goal=2000, recipes=[], plans=[])
    assert len(plan.snapshot(user_id)["plans"]) == 1


def test_daily_records_and_rollback(user_id):
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    plan.track(user_id, dict(date=yesterday, weight=66))
    plan.track(user_id, dict(date=today, water=250, weight=65.55, goal=2400))
    plan.track(user_id, dict(date=today, delta=500))
    with pytest.raises(ValueError):
        plan.track(user_id, dict(date=today, water=0, goal=0))
    data = plan.snapshot(user_id)
    assert data["days"][today] == dict(day=today, water=750, weight=65.55)
    assert data["water_goal"] == 2400
    assert data["days"][yesterday]["weight"] == 66
    plan.track(user_id, dict(date=today, weight="", delta=-1000))
    assert plan.snapshot(user_id)["days"][today] == dict(day=today, water=0, weight=None)


def test_invalid_inputs_and_duplicates(user_id):
    save_dish(user_id)
    with pytest.raises(ValueError):
        save_dish(user_id)
    for food, grams in [("Paneer", float("nan")), ("Paneer", -1), ("Unknown", 2)]:
        with pytest.raises(ValueError):
            plan.make_recipe(user_id, dict(name="Invalid", items=[dict(food=food, grams=grams)]))
    with pytest.raises(ValueError):
        plan.track(user_id, dict(date=tomorrow, weight=72))
    assert len(plan.snapshot(user_id)["recipes"]) == 1
