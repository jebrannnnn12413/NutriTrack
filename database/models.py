"""Account-scoped queries for profiles, food records and diary entries."""

import sqlite3
from datetime import date, datetime, timedelta

from database.db import connection
from modules.calculations import calculate_nutrition
from modules.food_data import SAMPLE_MENUS, get_default_foods

SAMPLE_MEAL_TIMES = ["08:05", "09:40", "13:10", "16:30", "19:45", "21:00", "21:30", "22:00"]

# Profile columns that may be changed through save_profile (a fixed list keeps the SQL safe)
PROFILE_FIELDS = [
    "display_name",
    "age",
    "sex",
    "height_cm",
    "weight_kg",
    "activity_level",
    "goal",
    "diet_type",
    "calorie_target",
    "protein_target",
    "carbs_target",
    "fat_target",
]

FOOD_FIELDS = [
    "category",
    "calories",
    "protein",
    "carbs",
    "fat",
    "fibre",
    "sugar",
    "sodium",
    "diet_type",
    "serving_g",
    "source",
    "external_id",
]


def count_users():
    with connection() as conn:
        return conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]


def create_user(username, password_hash):
    """Create the user and an empty profile. Returns the new user id, or None if the name is taken."""
    try:
        with connection() as conn:
            cursor = conn.execute(
                "INSERT INTO users (username, password_hash, created_at) VALUES (?, ?, ?)",
                (username, password_hash, datetime.now().isoformat(timespec="seconds")),
            )
            user_id = cursor.lastrowid
            conn.execute(
                "INSERT INTO profiles (user_id, display_name) VALUES (?, ?)", (user_id, username)
            )
            return user_id
    except sqlite3.IntegrityError:
        return None


def get_user_by_username(username):
    with connection() as conn:
        row = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    return dict(row) if row is not None else None


def get_user(user_id):
    with connection() as conn:
        row = conn.execute(
            "SELECT id, username, created_at FROM users WHERE id = ?", (user_id,)
        ).fetchone()
    return dict(row) if row is not None else None


def update_password_hash(user_id, password_hash):
    with connection() as conn:
        conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (password_hash, user_id))


def set_login_state(user_id, failed_attempts, locked_until):
    """Store the number of failed logins and (optionally) the time until which the account is locked."""
    with connection() as conn:
        conn.execute(
            "UPDATE users SET failed_attempts = ?, locked_until = ? WHERE id = ?",
            (failed_attempts, locked_until, user_id),
        )


# Profiles and settings
def get_profile(user_id):
    with connection() as conn:
        row = conn.execute("SELECT * FROM profiles WHERE user_id = ?", (user_id,)).fetchone()
    return dict(row) if row is not None else None


def save_profile(user_id, fields):
    """Update the given profile fields, for example {"age": 30, "goal": "lose"}."""
    names = []
    values = []
    for key in fields:
        if key in PROFILE_FIELDS:
            names.append(key + " = ?")
            values.append(fields[key])
    if len(names) == 0:
        return False, "Nothing to save."
    values.append(user_id)
    with connection() as conn:
        conn.execute("UPDATE profiles SET " + ", ".join(names) + " WHERE user_id = ?", values)
    return True, "Profile saved."


def load_settings(user_id):
    """Name and daily targets, using the same keys the Settings page has always used."""
    profile = get_profile(user_id)
    if profile is None:
        return {
            "display_name": "",
            "calorie_goal": 2000,
            "protein_goal": 100,
            "carbs_goal": 250,
            "fat_goal": 65,
        }
    return {
        "display_name": profile["display_name"],
        "calorie_goal": profile["calorie_target"],
        "protein_goal": profile["protein_target"],
        "carbs_goal": profile["carbs_target"],
        "fat_goal": profile["fat_target"],
    }


def save_settings(user_id, settings):
    ok, message = save_profile(
        user_id,
        {
            "display_name": settings["display_name"],
            "calorie_target": settings["calorie_goal"],
            "protein_target": settings["protein_goal"],
            "carbs_target": settings["carbs_goal"],
            "fat_target": settings["fat_goal"],
        },
    )
    if ok:
        return True, "Settings saved."
    return False, message


def food_from_row(row):
    return {
        "food_id": row["id"],
        "food_name": row["name"],
        "category": row["category"],
        "calories": row["calories"],
        "protein": row["protein"],
        "carbs": row["carbs"],
        "fat": row["fat"],
        "fibre": row["fibre"],
        "sugar": row["sugar"],
        "sodium": row["sodium"],
        "diet_type": row["diet_type"],
        "serving_g": row["serving_g"],
        "source": row["source"],
        "external_id": row["external_id"],
    }


def load_foods(user_id):
    with connection() as conn:
        rows = conn.execute(
            "SELECT * FROM foods WHERE owner_user_id = ? ORDER BY name COLLATE NOCASE", (user_id,)
        ).fetchall()
    return [food_from_row(row) for row in rows]


def get_food(user_id, name):
    with connection() as conn:
        row = conn.execute(
            "SELECT * FROM foods WHERE owner_user_id = ? AND name = ?", (user_id, name)
        ).fetchone()
    return food_from_row(row) if row is not None else None


def _food_values(food):
    """The food fields in the order of FOOD_FIELDS (missing optional fields become None / defaults)."""
    return [
        food["category"],
        food["calories"],
        food["protein"],
        food["carbs"],
        food["fat"],
        food.get("fibre"),
        food.get("sugar"),
        food.get("sodium"),
        food.get("diet_type", "non_vegetarian"),
        food.get("serving_g"),
        food.get("source", "manual"),
        food.get("external_id", ""),
    ]


def add_food(user_id, food):
    try:
        with connection() as conn:
            conn.execute(
                "INSERT INTO foods (owner_user_id, name, category, calories, protein, carbs, fat, fibre, sugar, "
                "sodium, diet_type, serving_g, source, external_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [user_id, food["food_name"]] + _food_values(food),
            )
    except sqlite3.IntegrityError:
        return False, "A food named '" + food["food_name"] + "' already exists."
    return True, "'" + food["food_name"] + "' was added to the food database."


def update_food(user_id, old_name, updated_food):
    values = _food_values(updated_food)
    try:
        with connection() as conn:
            cursor = conn.execute(
                "UPDATE foods SET name = ?, category = ?, calories = ?, protein = ?, carbs = ?, fat = ?, fibre = ?, "
                "sugar = ?, sodium = ?, diet_type = ?, serving_g = ?, source = ?, external_id = ? "
                "WHERE owner_user_id = ? AND name = ?",
                [updated_food["food_name"]] + values + [user_id, old_name],
            )
            changed = cursor.rowcount
    except sqlite3.IntegrityError:
        return False, "A food named '" + updated_food["food_name"] + "' already exists."
    if changed == 0:
        return False, "That food could not be found."
    return True, "'" + updated_food["food_name"] + "' was updated."


def delete_food(user_id, name):
    with connection() as conn:
        cursor = conn.execute("DELETE FROM foods WHERE owner_user_id = ? AND name = ?", (user_id, name))
        changed = cursor.rowcount
    if changed == 0:
        return False, "That food could not be found."
    return True, "'" + name + "' was deleted from the food database."


def seed_default_foods(user_id):
    """Add the built-in foods this user does not have yet. Returns how many were added."""
    with connection() as conn:
        before = conn.total_changes
        conn.executemany(
            "INSERT OR IGNORE INTO foods (owner_user_id, name, category, calories, protein, carbs, fat, fibre, sugar, "
            "sodium, diet_type, serving_g, source, external_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [[user_id, food["food_name"]] + _food_values(food) for food in get_default_foods()],
        )
        return conn.total_changes - before


def entry_from_row(row):
    return {
        "entry_id": row["id"],
        "date": row["log_date"],
        "time": row["log_time"],
        "food_name": row["food_name"],
        "category": row["category"],
        "quantity": row["quantity_g"],
        "calories": row["calories"],
        "protein": row["protein"],
        "carbs": row["carbs"],
        "fat": row["fat"],
        "fibre": row["fibre"],
        "source": row["source"],
    }


def load_log(user_id):
    """All log entries of this user, oldest first."""
    with connection() as conn:
        rows = conn.execute(
            "SELECT * FROM food_log WHERE user_id = ? ORDER BY log_date, log_time, id", (user_id,)
        ).fetchall()
    return [entry_from_row(row) for row in rows]


def nutrients_for(food, quantity):
    """Nutrients eaten for a quantity in grams: (calories, protein, carbs, fat, fibre or None)."""
    calories, protein, carbs, fat = calculate_nutrition(food, quantity)
    fibre = None
    if food.get("fibre") is not None:
        fibre = round(food["fibre"] * quantity / 100, 1)
    return calories, protein, carbs, fat, fibre


def add_log_entry(user_id, date_text, food, quantity, time_text=None, source="manual"):
    if time_text is None:
        time_text = datetime.now().strftime("%H:%M")
    calories, protein, carbs, fat, fibre = nutrients_for(food, quantity)
    with connection() as conn:
        conn.execute(
            "INSERT INTO food_log (user_id, log_date, log_time, food_name, category, quantity_g, calories, protein, "
            "carbs, fat, fibre, source) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                user_id,
                date_text,
                time_text,
                food["food_name"],
                food.get("category", ""),
                quantity,
                calories,
                protein,
                carbs,
                fat,
                fibre,
                source,
            ),
        )
    return True, (
        "Added "
        + str(round(quantity))
        + " g of "
        + food["food_name"]
        + " ("
        + str(round(calories))
        + " kcal) to "
        + date_text
        + "."
    )


def update_log_entry(user_id, entry_id, date_text, food, quantity, time_text=None, previous=None):
    """Change an entry. The original time is kept. The WHERE clause makes sure it is this user's entry."""
    calories, protein, carbs, fat, fibre = nutrients_for(food, quantity)
    with connection() as conn:
        if previous is not None:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT * FROM food_log WHERE user_id=? AND id=?", (user_id, entry_id)
            ).fetchone()
            if not row or entry_from_row(row) != previous:
                return False, "This meal changed. Refresh your diary before editing."
        cursor = conn.execute(
            "UPDATE food_log SET log_date = ?, food_name = ?, category = ?, quantity_g = ?, calories = ?, "
            "protein = ?, carbs = ?, fat = ?, fibre = ?, log_time = COALESCE(?, log_time) WHERE id = ? AND user_id = ?",
            (
                date_text,
                food["food_name"],
                food.get("category", ""),
                quantity,
                calories,
                protein,
                carbs,
                fat,
                fibre,
                time_text,
                entry_id,
                user_id,
            ),
        )
        changed = cursor.rowcount
    if changed == 0:
        return False, "That entry could not be found."
    return True, "The entry was updated."


def delete_log_entry(user_id, entry_id):
    with connection() as conn:
        cursor = conn.execute("DELETE FROM food_log WHERE id = ? AND user_id = ?", (entry_id, user_id))
        changed = cursor.rowcount
    if changed == 0:
        return False, "That entry could not be found."
    return True, "The entry was deleted."


def clear_log(user_id):
    with connection() as conn:
        conn.execute("DELETE FROM food_log WHERE user_id = ?", (user_id,))
    return True, "All log entries were deleted."


def delete_demo_entries(user_id):
    """Remove only the example entries created by 'Add demo data'."""
    with connection() as conn:
        cursor = conn.execute("DELETE FROM food_log WHERE user_id = ? AND source = 'demo'", (user_id,))
        removed = cursor.rowcount
    return True, "Removed " + str(removed) + " demo entries."


def count_log_entries(user_id, source=None):
    with connection() as conn:
        if source is None:
            row = conn.execute("SELECT COUNT(*) FROM food_log WHERE user_id = ?", (user_id,)).fetchone()
        else:
            row = conn.execute(
                "SELECT COUNT(*) FROM food_log WHERE user_id = ? AND source = ?", (user_id, source)
            ).fetchone()
    return row[0]


def add_sample_data(user_id, days=14):
    """Add example entries for the last few days (useful for a demo). They are marked as source 'demo'."""
    scales = [1.0, 0.9, 1.1, 1.2, 0.8]
    foods = {}
    for food in load_foods(user_id):
        foods[food["food_name"]] = food
    entries = []
    for day_number in range(days):
        if day_number == 6:
            continue
        day = date.today() - timedelta(days=day_number)
        menu = SAMPLE_MENUS[day_number % len(SAMPLE_MENUS)]
        scale = scales[day_number % len(scales)]
        for position in range(len(menu)):
            food_name, grams = menu[position]
            if food_name not in foods:
                continue
            amount = round(grams * scale)
            nutrients = nutrients_for(foods[food_name], amount)
            entries.append(
                dict(
                    date=day.isoformat(),
                    time=SAMPLE_MEAL_TIMES[position],
                    food_name=food_name,
                    category=foods[food_name]["category"],
                    quantity=amount,
                    source="demo",
                    **dict(zip(["calories", "protein", "carbs", "fat", "fibre"], nutrients)),
                )
            )
    added = insert_log_entries(user_id, entries)
    return True, "Added " + str(added) + " example entries for the last " + str(days) + " days."


def insert_log_entries(user_id, entries):
    """Save many ready-made entries (used by the CSV import). Returns how many were saved."""
    with connection() as conn:
        for entry in entries:
            conn.execute(
                "INSERT INTO food_log (user_id, log_date, log_time, food_name, category, quantity_g, calories, "
                "protein, carbs, fat, fibre, source) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    user_id,
                    entry["date"],
                    entry.get("time", ""),
                    entry["food_name"],
                    entry.get("category", ""),
                    entry["quantity"],
                    entry["calories"],
                    entry["protein"],
                    entry["carbs"],
                    entry["fat"],
                    entry.get("fibre"),
                    entry.get("source", "imported"),
                ),
            )
    return len(entries)
