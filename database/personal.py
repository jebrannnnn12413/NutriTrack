"""Private preferences, reviewed portions and retry-safe meal submissions."""

import json
import re
from datetime import datetime
from uuid import uuid4

from database import db, models
from database.planning import number, on_day

SCHEMA = """
CREATE TABLE IF NOT EXISTS preferences (
 uid INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
 ref TEXT NOT NULL UNIQUE, settings TEXT NOT NULL DEFAULT '{}', portions TEXT NOT NULL DEFAULT '{}');
CREATE TABLE IF NOT EXISTS submissions (
 uid INTEGER REFERENCES users(id) ON DELETE CASCADE, token TEXT, PRIMARY KEY(uid,token));
CREATE TABLE IF NOT EXISTS corrections (
 uid INTEGER REFERENCES users(id) ON DELETE CASCADE, prediction TEXT, selected TEXT, engine TEXT,
 count INTEGER NOT NULL DEFAULT 1, PRIMARY KEY(uid,prediction,selected,engine));
"""
# Approximate recipes. An account can replace any of these defaults.
EXTRAS = [
    ("Masala chai", 60, 1.6, 9, 2, 150),
    ("Paratha", 300, 7, 42, 11, 75),
    ("Chicken biryani", 175, 9, 21, 6, 250),
    ("Paneer curry", 210, 10, 8, 15, 150),
    ("Aloo paratha", 235, 5, 35, 8, 110),
    ("Rajma chawal", 130, 5, 23, 2, 250),
    ("Khichdi", 116, 4, 19, 2.7, 180),
    ("Vegetable curry", 104, 3, 14, 4, 150),
    ("Lassi", 90, 3, 14, 2.5, 200),
    ("Kahwa", 24, 0, 6, 0, 150),
    ("Rogan josh", 205, 16, 4, 14, 150),
    ("Chicken curry", 170, 15, 5, 10, 150),
]


def load(uid):
    with db.connection() as c:
        row = c.execute("SELECT * FROM preferences WHERE uid=?", (uid,)).fetchone()
        if not row:
            added = c.execute(
                "INSERT OR IGNORE INTO preferences(uid,ref) VALUES(?,?)", (uid, uuid4().hex)
            )
            if added.rowcount:
                for name, k, p, carb, fat, g in EXTRAS:
                    diet = "non_vegetarian" if "Chicken" in name or "Rogan" in name else "vegetarian"
                    c.execute(
                        """INSERT OR IGNORE INTO foods(owner_user_id,name,category,calories,protein,carbs,fat,
     diet_type,serving_g,source) VALUES(?,?,?,?,?,?,?,?,?,?)""",
                        (uid, name, "Indian estimates", k, p, carb, fat, diet, g, "seed"),
                    )
            row = c.execute("SELECT * FROM preferences WHERE uid=?", (uid,)).fetchone()
        feedback = [
            dict(x)
            for x in c.execute(
                "SELECT prediction,selected,engine,count FROM corrections WHERE uid=? ORDER BY count DESC",
                (uid,),
            )
        ]
    return dict(
        ref=row["ref"],
        settings=json.loads(row["settings"]),
        portions=json.loads(row["portions"]),
        feedback=feedback,
    )


def update(uid, data):
    load(uid)
    with db.connection() as c:
        if data.get("clear") is True:
            c.execute("UPDATE preferences SET settings='{}', portions='{}' WHERE uid=?", (uid,))
            c.execute("DELETE FROM corrections WHERE uid=?", (uid,))
            return
        config = {
            k: str(data.get(k, "")).strip()[:240] for k in ("likes", "avoid", "allergies", "routine")
        }
        for key, limit in [("budget", 10000), ("target", 700)]:
            if data.get(key):
                config[key] = number(data[key], 1, limit)
        for key in ("prices", "iron", "calcium"):
            values = data.get(key, {})
            if not isinstance(values, dict) or len(values) > 500:
                raise ValueError("Check your food details.")
            config[key] = {k[:60]: number(v, 0, 100000) for k, v in values.items() if v != ""}
        c.execute("UPDATE preferences SET settings=? WHERE uid=?", (json.dumps(config), uid))
        if data.get("resetPortions"):
            c.execute("UPDATE preferences SET portions='{}' WHERE uid=?", (uid,))


def allowed(foods, settings):
    excluded = [
        x.strip().casefold()
        for k in ("avoid", "allergies")
        for x in settings.get(k, "").split(",")
        if x.strip()
    ]
    likes = [x.strip().casefold() for x in settings.get("likes", "").split(",") if x.strip()]

    def matches(f, patterns):
        return any(t in f["food_name"].casefold() for t in patterns)

    return sorted((f for f in foods if not matches(f, excluded)), key=lambda f: not matches(f, likes))


def commit(uid, data, demo):
    items = data["items"]
    if not isinstance(items, list) or not 1 <= len(items) <= 30:
        raise ValueError("Review 1 to 30 foods.")
    day = on_day(data["date"])
    time = datetime.strptime(data["time"], "%H:%M").strftime("%H:%M")
    token = data["token"]
    if not re.fullmatch("[a-zA-Z0-9-]{12,64}", token):
        raise ValueError("Reopen the meal editor.")
    with db.connection() as c:
        c.execute("BEGIN IMMEDIATE")
        account = c.execute("SELECT ref,portions FROM preferences WHERE uid=?", (uid,)).fetchone()
        if not account or data["ref"] != account["ref"]:
            raise ValueError("Sign in to the original account.")
        if not c.execute("INSERT OR IGNORE INTO submissions VALUES(?,?)", (uid, token)).rowcount:
            return "Already logged."
        portions = json.loads(account["portions"])
        for item in items:
            row = c.execute(
                "SELECT * FROM foods WHERE owner_user_id=? AND name=?", (uid, item["name"])
            ).fetchone()
            if not row:
                raise ValueError("A food is missing. Choose a saved item for each row.")
            food = models.food_from_row(row)
            g = round(number(item["grams"], 0.1, 5000), 1)
            values = models.nutrients_for(food, g)
            c.execute(
                """INSERT INTO food_log(user_id,log_date,log_time,food_name,category,quantity_g,calories,
   protein,carbs,fat,fibre,source) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    uid,
                    day,
                    time,
                    row["name"],
                    row["category"],
                    g,
                    *values,
                    "demo" if demo else "manual",
                ),
            )
            unit = item.get("unit")
            if item.get("remember") and unit in ("piece", "bowl", "glass", "cup", "spoon", "plate"):
                portions[row["name"] + "|" + unit] = round(g / number(item["count"], 0.1, 100), 2)
            if item.get("prediction") and item.get("feedback"):
                c.execute(
                    """INSERT INTO corrections(uid,prediction,selected,engine) VALUES(?,?,?,?)
     ON CONFLICT(uid,prediction,selected,engine) DO UPDATE SET count=count+1""",
                    (
                        uid,
                        str(item["prediction"])[:70],
                        row["name"],
                        str(item.get("engine", "local"))[:30],
                    ),
                )
        c.execute("UPDATE preferences SET portions=? WHERE uid=?", (json.dumps(portions), uid))
    return "Meal saved."
