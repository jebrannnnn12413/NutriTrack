from datetime import date

from database import db, models


def test_initialize_is_safe_to_repeat(database):
    db.initialize_database()
    db.initialize_database()
    assert models.count_users() == 0


def test_new_user_gets_own_copy_of_built_in_foods(user_id):
    foods = models.load_foods(user_id)
    assert len(foods) == 39
    assert models.seed_default_foods(user_id) == 0


def test_restore_adds_only_missing_foods(user_id):
    models.delete_food(user_id, "Paneer")
    assert models.seed_default_foods(user_id) == 1
    assert models.get_food(user_id, "Paneer") is not None


def test_food_crud_and_duplicate_protection(user_id):
    food = {
        "food_name": "Tofu",
        "category": "Pulses",
        "calories": 144,
        "protein": 15.8,
        "carbs": 2.8,
        "fat": 8.7,
        "fibre": 2.3,
        "diet_type": "vegan",
        "serving_g": 100,
    }
    assert models.add_food(user_id, food)[0] is True
    assert models.add_food(user_id, dict(food, food_name="TOFU"))[0] is False
    updated = dict(food, food_name="Firm tofu", calories=150)
    assert models.update_food(user_id, "Tofu", updated)[0] is True
    assert models.get_food(user_id, "Tofu") is None
    assert models.get_food(user_id, "Firm tofu")["calories"] == 150
    assert models.update_food(user_id, "Missing", updated)[0] is False
    assert models.update_food(user_id, "Firm tofu", dict(updated, food_name="Paneer"))[0] is False
    assert models.delete_food(user_id, "Firm tofu")[0] is True
    assert models.delete_food(user_id, "Firm tofu")[0] is False


def test_log_entry_nutrients_come_from_the_formula(user_id):
    paneer = models.get_food(user_id, "Paneer")
    oats = models.get_food(user_id, "Rolled oats (raw)")
    assert models.add_log_entry(user_id, "2026-12-01", paneer, 150, "12:30")[0] is True
    models.add_log_entry(user_id, "2026-12-01", oats, 50, "08:00")
    entries = models.load_log(user_id)
    assert [e["food_name"] for e in entries] == ["Rolled oats (raw)", "Paneer"]
    paneer_entry = entries[1]
    assert (
        paneer_entry["calories"] == 444.0
        and paneer_entry["protein"] == 27.5
        and paneer_entry["quantity"] == 150
    )
    assert paneer_entry["category"] == "Dairy & Eggs" and paneer_entry["source"] == "manual"
    assert entries[0]["fibre"] == 5.3


def test_update_keeps_time_and_delete_removes(user_id):
    rice = models.get_food(user_id, "White rice (cooked)")
    models.add_log_entry(user_id, "2026-12-01", rice, 100, "19:15")
    entry_id = models.load_log(user_id)[0]["entry_id"]
    assert models.update_log_entry(user_id, entry_id, "2026-12-02", rice, 200)[0] is True
    entry = models.load_log(user_id)[0]
    assert entry["date"] == "2026-12-02" and entry["time"] == "19:15" and entry["calories"] == 260.0
    assert models.update_log_entry(user_id, 9999, "2026-12-02", rice, 200)[0] is False
    assert models.delete_log_entry(user_id, entry_id)[0] is True
    assert models.delete_log_entry(user_id, entry_id)[0] is False
    assert models.load_log(user_id) == []


def test_demo_data_is_marked_and_can_be_removed_alone(user_id):
    models.add_log_entry(
        user_id, date.today().isoformat(), models.get_food(user_id, "Banana"), 100, "10:00"
    )
    ok, message = models.add_sample_data(user_id)
    assert ok and models.count_log_entries(user_id, "demo") > 50
    assert models.count_log_entries(user_id, "manual") == 1
    models.delete_demo_entries(user_id)
    assert models.count_log_entries(user_id) == 1
    models.clear_log(user_id)
    assert models.count_log_entries(user_id) == 0


def test_settings_roundtrip_and_profile_whitelist(user_id):
    assert models.load_settings(user_id)["calorie_goal"] == 2000
    settings = {
        "display_name": "Jebran",
        "calorie_goal": 2300,
        "protein_goal": 120,
        "carbs_goal": 280,
        "fat_goal": 70,
    }
    assert models.save_settings(user_id, settings)[0] is True
    assert models.load_settings(user_id) == settings
    ok, _ = models.save_profile(user_id, {"user_id": 999, "password_hash": "x", "age": 30})
    assert (
        ok
        and models.get_profile(user_id)["user_id"] == user_id
        and models.get_profile(user_id)["age"] == 30
    )
    assert models.save_profile(user_id, {"nonsense": 1})[0] is False


def test_demo_data_covers_the_requested_number_of_days(user_id):
    from datetime import timedelta

    models.add_sample_data(user_id, 30)
    entries = models.load_log(user_id)
    days = sorted({entry["date"] for entry in entries})
    assert len(days) == 29
    assert (
        days[-1] == date.today().isoformat()
        and days[0] == (date.today() - timedelta(days=29)).isoformat()
    )
    assert {entry["source"] for entry in entries} == {"demo"}
    assert all(entry["time"] != "" for entry in entries)
    models.clear_log(user_id)
    models.add_sample_data(user_id, 90)
    assert len({entry["date"] for entry in models.load_log(user_id)}) == 89
