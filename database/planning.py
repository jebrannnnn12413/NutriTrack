"""Extra tables for Studio. A planned recipe is a snapshot, independent of diary totals."""

import json
import math
from datetime import date, timedelta

from database import db, models

TIMES = {"Breakfast": "08:30", "Lunch": "13:00", "Snack": "16:30", "Dinner": "19:30"}
KEYS = ("calories", "protein", "carbs", "fat", "fibre")
TABLES = """
CREATE TABLE IF NOT EXISTS activity (
 uid INTEGER REFERENCES users(id) ON DELETE CASCADE, day TEXT, steps INTEGER, minutes REAL, sleep REAL, PRIMARY KEY(uid,day));

CREATE TABLE IF NOT EXISTS wellness (
    uid INTEGER REFERENCES users(id) ON DELETE CASCADE, day TEXT, water INTEGER, weight REAL,
    PRIMARY KEY (uid,day));
CREATE TABLE IF NOT EXISTS water_targets (
    uid INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE, goal INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS recipes (
    id INTEGER PRIMARY KEY AUTOINCREMENT, uid INTEGER REFERENCES users(id) ON DELETE CASCADE,
    name TEXT NOT NULL COLLATE NOCASE, ingredients TEXT NOT NULL, UNIQUE(uid,name));
CREATE TABLE IF NOT EXISTS plans (
    id INTEGER PRIMARY KEY AUTOINCREMENT, uid INTEGER REFERENCES users(id) ON DELETE CASCADE,
    day TEXT NOT NULL, meal TEXT NOT NULL, name TEXT NOT NULL, ingredients TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS plans_by_user ON plans(uid,day);
"""


def initialize():
    from database.personal import SCHEMA as preferences
    from database.recovery import TABLES as security

    with db.connection() as c:
        c.executescript("BEGIN IMMEDIATE;" + TABLES + preferences + security)
        if "method" not in {row["name"] for row in c.execute("PRAGMA table_info(recipes)")}:
            c.execute("ALTER TABLE recipes ADD COLUMN method TEXT NOT NULL DEFAULT ''")

        c.execute(f"PRAGMA user_version = {db.SCHEMA_VERSION}")


def number(value, low, high):
    x = float(value)
    if not math.isfinite(x) or not low <= x <= high:
        raise ValueError(f"Enter a value from {low} to {high}.")
    return x


def on_day(value, future=False):
    d = date.fromisoformat(value)
    if d < date(1900, 1, 1) or (not future and d > date.today()):
        raise ValueError("Check your date. Future dates are for planning only.")
    return d.isoformat()


def snapshot(uid):
    with db.connection() as c:
        days = {
            r["day"]: dict(r)
            for r in c.execute("SELECT day,water,weight FROM wellness WHERE uid=? ORDER BY day", (uid,))
        }
        target = c.execute("SELECT goal FROM water_targets WHERE uid=?", (uid,)).fetchone()
        recipes = [
            dict(r)
            for r in c.execute(
                "SELECT id,name,ingredients,method FROM recipes WHERE uid=? ORDER BY name", (uid,)
            )
        ]
        plans = [
            dict(r)
            for r in c.execute(
                "SELECT id,day,meal,name,ingredients FROM plans WHERE uid=? ORDER BY day,id", (uid,)
            )
        ]
    for r in recipes + plans:
        r["ingredients"] = json.loads(r["ingredients"])
    return dict(days=days, water_goal=target[0] if target else 2000, recipes=recipes, plans=plans)


def track(uid, data):
    day = on_day(data["date"])
    with db.connection() as c:
        c.execute("INSERT OR IGNORE INTO wellness(uid,day) VALUES(?,?)", (uid, day))
        if "water" in data:
            ml = None if data["water"] == "" else int(number(data["water"], 0, 30000))
            c.execute("UPDATE wellness SET water=? WHERE uid=? AND day=?", (ml, uid, day))
        if "delta" in data:
            amount = int(number(data["delta"], -1000, 1000))
            c.execute(
                "UPDATE wellness SET water=MIN(30000,MAX(0,COALESCE(water,0)+?)) WHERE uid=? AND day=?",
                (amount, uid, day),
            )
        if "weight" in data:
            kg = None if data["weight"] == "" else round(number(data["weight"], 1, 700), 2)
            c.execute("UPDATE wellness SET weight=? WHERE uid=? AND day=?", (kg, uid, day))
        if "goal" in data:
            goal = int(number(data["goal"], 100, 20000))
            c.execute("INSERT OR REPLACE INTO water_targets VALUES(?,?)", (uid, goal))
    return "Daily record saved."


def make_recipe(uid, data):
    name = data["name"].strip()
    method = str(data.get("method", "")).strip()
    if len(method) > 600:
        raise ValueError("Use at most 600 characters for recipe notes.")
    if not 1 <= len(name) <= 60 or not 1 <= len(data["items"]) <= 30:
        raise ValueError("Give the recipe a name and choose 1 to 30 ingredients.")
    foods = {f["food_name"]: f for f in models.load_foods(uid)}
    items = []
    for row in data["items"]:
        food = foods.get(row["food"])
        if not food:
            raise ValueError("Choose a saved food for each ingredient.")
        g = round(number(row["grams"], 0.1, 5000), 1)
        # Save the original per-100 g values to keep plans stable after library edits.
        items.append(
            dict(
                name=food["food_name"], category=food["category"], grams=g, **{k: food[k] for k in KEYS}
            )
        )
    with db.connection() as c:
        if data.get("id"):
            changed = c.execute(
                "UPDATE OR IGNORE recipes SET name=?,ingredients=?,method=? WHERE uid=? AND id=?",
                (name, json.dumps(items), method, uid, data["id"]),
            )
        else:
            changed = c.execute(
                "INSERT OR IGNORE INTO recipes(uid,name,ingredients,method) VALUES(?,?,?,?)",
                (uid, name, json.dumps(items), method),
            )
        if not changed.rowcount:
            raise ValueError("Choose a unique name or reopen this recipe.")
    return "Recipe saved."


def use_recipe(uid, data, demo):
    action = data["action"]
    with db.connection() as c:
        c.execute("BEGIN IMMEDIATE")
        if action in ("discard", "complete"):
            row = c.execute("SELECT * FROM plans WHERE uid=? AND id=?", (uid, data["id"])).fetchone()
            if not row:
                raise ValueError("This meal is no longer planned. Refresh the page.")
            c.execute("DELETE FROM plans WHERE uid=? AND id=?", (uid, data["id"]))
            if action == "discard":
                return "Removed from the plan."
            items = json.loads(row["ingredients"])
            day, meal = on_day(row["day"]), row["meal"]
        else:
            row = c.execute("SELECT * FROM recipes WHERE uid=? AND id=?", (uid, data["id"])).fetchone()
            if not row:
                raise ValueError("Recipe not found.")
            if action == "remove":
                c.execute("DELETE FROM recipes WHERE uid=? AND id=?", (uid, data["id"]))
                return "Recipe removed. Saved plans are unchanged."
            if action not in ("plan", "log"):
                raise ValueError("Choose a valid action.")
            items = json.loads(row["ingredients"])
            day = on_day(data["date"], future=action == "plan")
            meal = data["meal"]
            if meal not in TIMES:
                raise ValueError("Choose a meal.")
            servings = number(data["servings"], 0.1, 20)
            for item in items:
                item["grams"] = number(round(item["grams"] * servings, 1), 0.1, 5000)
            if action == "plan":
                c.execute(
                    "INSERT INTO plans(uid,day,meal,name,ingredients) VALUES(?,?,?,?,?)",
                    (uid, day, meal, row["name"], json.dumps(items)),
                )
                return "Added to your plan."
        for item in items:
            values = models.nutrients_for(item, item["grams"])
            c.execute(
                """INSERT INTO food_log(user_id,log_date,log_time,food_name,category,quantity_g,
                      calories,protein,carbs,fat,fibre,source) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    uid,
                    day,
                    TIMES[meal],
                    item["name"],
                    item["category"],
                    item["grams"],
                    *values,
                    "demo" if demo else "manual",
                ),
            )
    return "Meal logged for " + day + "."


def examples(uid):
    """Fictional examples for the disposable demo account only."""
    today = date.today()
    for i in range(20):
        track(
            uid,
            dict(
                date=(today - timedelta(days=i)).isoformat(),
                water=[1250, 2000, 1500, 1750, 1500, 2250, 1000][i % 7],
                weight=round(68.3 + i * 0.06 + math.sin(i) * 0.18, 1),
            ),
        )
    menus = [
        (
            "Banana walnut oats",
            [("Rolled oats (raw)", 55), ("Banana", 100), ("Milk (whole)", 150), ("Walnuts", 15)],
        ),
        (
            "Chicken rice bowl",
            [("Chicken breast (cooked)", 125), ("White rice (cooked)", 160), ("Broccoli (raw)", 80)],
        ),
        ("Paneer & roti", [("Paneer", 100), ("Roti (cooked)", 75), ("Tomato (raw)", 60)]),
        ("Rajma rice", [("Rajma (boiled)", 130), ("White rice (cooked)", 160)]),
        ("Apple & curd", [("Apple", 95), ("Curd (whole milk)", 150), ("Almonds", 15)]),
        ("Dal with roti", [("Dal (cooked)", 160), ("Roti (cooked)", 70), ("Ghee", 5)]),
    ]
    for title, ingredients in menus:
        make_recipe(uid, dict(name=title, items=[dict(food=f, grams=g) for f, g in ingredients]))
    ids = {r["name"]: r["id"] for r in snapshot(uid)["recipes"]}
    for offset, meal, idx in [
        (0, "Dinner", 2),
        (1, "Breakfast", 0),
        (1, "Lunch", 1),
        (1, "Dinner", 5),
        (2, "Lunch", 3),
        (3, "Snack", 4),
    ]:
        use_recipe(
            uid,
            dict(
                action="plan",
                id=ids[menus[idx][0]],
                date=(today + timedelta(days=offset)).isoformat(),
                servings=1,
                meal=meal,
            ),
            True,
        )
