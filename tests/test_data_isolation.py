"""One user must never be able to read or change another user's data."""

from database import models
from modules import csv_io


def test_log_entries_are_private(user_id, other_user_id):
    models.add_log_entry(user_id, "2026-12-01", models.get_food(user_id, "Paneer"), 100)
    assert len(models.load_log(user_id)) == 1
    assert models.load_log(other_user_id) == []


def test_other_user_cannot_edit_or_delete_my_entry(user_id, other_user_id):
    models.add_log_entry(user_id, "2026-12-01", models.get_food(user_id, "Paneer"), 100)
    entry_id = models.load_log(user_id)[0]["entry_id"]
    their_food = models.get_food(other_user_id, "Banana")
    assert models.update_log_entry(other_user_id, entry_id, "2026-12-05", their_food, 999)[0] is False
    assert models.delete_log_entry(other_user_id, entry_id)[0] is False
    entry = models.load_log(user_id)[0]
    assert entry["food_name"] == "Paneer" and entry["quantity"] == 100 and entry["date"] == "2026-12-01"


def test_clear_log_only_clears_own_entries(user_id, other_user_id):
    models.add_log_entry(user_id, "2026-12-01", models.get_food(user_id, "Paneer"), 100)
    models.add_log_entry(other_user_id, "2026-12-01", models.get_food(other_user_id, "Banana"), 100)
    models.clear_log(user_id)
    assert models.load_log(user_id) == [] and len(models.load_log(other_user_id)) == 1


def test_foods_are_private(user_id, other_user_id):
    food = {
        "food_name": "My secret recipe",
        "category": "Mine",
        "calories": 100,
        "protein": 5,
        "carbs": 10,
        "fat": 3,
    }
    models.add_food(user_id, food)
    assert models.get_food(other_user_id, "My secret recipe") is None
    assert models.delete_food(other_user_id, "My secret recipe")[0] is False
    assert models.update_food(other_user_id, "My secret recipe", dict(food, calories=1))[0] is False
    assert models.get_food(user_id, "My secret recipe")["calories"] == 100
    assert models.add_food(other_user_id, food)[0] is True


def test_profiles_and_settings_are_private(user_id, other_user_id):
    models.save_settings(
        user_id,
        {
            "display_name": "A",
            "calorie_goal": 3000,
            "protein_goal": 150,
            "carbs_goal": 300,
            "fat_goal": 90,
        },
    )
    assert models.load_settings(other_user_id)["calorie_goal"] == 2000


def test_exports_contain_only_own_data(user_id, other_user_id):
    models.add_log_entry(user_id, "2026-12-01", models.get_food(user_id, "Paneer"), 100)
    models.add_log_entry(other_user_id, "2026-12-01", models.get_food(other_user_id, "Banana"), 100)
    text = csv_io.export_log_csv(user_id)
    assert "Paneer" in text and "Banana" not in text


def test_deleting_a_user_removes_their_rows(user_id, other_user_id):
    from database import db

    models.add_log_entry(user_id, "2026-12-01", models.get_food(user_id, "Paneer"), 100)
    with db.connection() as conn:
        conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
    assert models.load_foods(user_id) == [] and models.load_log(user_id) == []
    assert len(models.load_foods(other_user_id)) == 39
