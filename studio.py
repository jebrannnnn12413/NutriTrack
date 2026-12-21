"""NutriTrack Studio. Thin web routes over the project's existing Python modules."""

import json
import logging
import os
import secrets
import webbrowser
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from threading import Timer
from time import monotonic

from flask import Flask, Response, g, jsonify, request, session
from werkzeug.exceptions import HTTPException

from ai import coach, nutrition_tools
from ai.config import get_secret
from ai.llm_client import LLMError, create_llm_client
from ai.search import note_count
from database import auth, db, models, personal, planning, recovery
from ml.calorie_prediction import run_pipeline
from modules import analytics, csv_io, insights
from modules import calculations as calc
from recommendations import meals, nutrition_targets, recommendation_engine, weekly
from services import catalog, labels, packages
from services import nutrition_api as usda
from services.studio8 import blueprint
from services.workspace import PRICES, routes
from vision import scanner
from vision.food_recognition import PhotoError

ROOT = Path(__file__).resolve().parent
app = Flask(__name__)
app.register_blueprint(routes)
app.register_blueprint(blueprint)
app.config.update(
    SECRET_KEY=os.getenv("NUTRITRACK_SECRET") or secrets.token_hex(32),
    MAX_CONTENT_LENGTH=11 * 1024 * 1024,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Strict",
    SESSION_COOKIE_NAME="nt_studio",
    SESSION_COOKIE_SECURE=os.getenv("NT_HTTPS") == "1",
)
db.initialize_database()
planning.initialize()


def invalid(errors):
    if errors:
        raise ValueError(" ".join(errors))


def checked(outcome):
    ok, message = outcome
    if not ok:
        raise ValueError(message)
    return jsonify(message=message)


@app.errorhandler(Exception)
def problem(error):
    if isinstance(error, HTTPException):
        return jsonify(error=error.description), error.code
    if isinstance(error, (KeyError, TypeError)):
        return jsonify(error="Check the required fields and try again."), 400
    if isinstance(error, (ValueError, PhotoError, usda.SearchError, LLMError)):
        return jsonify(error=str(error)), 400
    app.logger.error(
        json.dumps(dict(event="request_error", endpoint=request.endpoint, kind=type(error).__name__))
    )
    return jsonify(error="This operation failed. Check your data and try again."), 500


@app.before_request
def authorize():
    g.started = monotonic()
    if not request.path.startswith("/api/"):
        return
    if request.method != "GET":
        if (
            request.headers.get("X-NutriTrack") != "studio"
            or request.headers.get("Sec-Fetch-Site") == "cross-site"
        ):
            return jsonify(error="Open NutriTrack and try again."), 403
    if request.endpoint in ("access", "logout"):
        return
    g.uid = session.get("uid")
    if g.uid and session.get("generation", 0) != recovery.generation(g.uid):
        session.clear()
        g.uid = None
    if not g.uid or not models.get_user(g.uid):
        if request.endpoint == "state":
            return jsonify(signed_out=True)
        return jsonify(error="Please sign in."), 401


@app.after_request
def privacy(response):
    if request.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
        elapsed = round((monotonic() - g.started) * 1000, 1)
        response.headers["Server-Timing"] = f"app;dur={elapsed}"
        logging.getLogger("nutritrack").info(
            json.dumps(
                dict(
                    event="request",
                    endpoint=request.endpoint,
                    status=response.status_code,
                    duration_ms=elapsed,
                )
            )
        )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'; img-src 'self' blob: data:; "
        "style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
    )
    return response


@lru_cache(maxsize=1)
def _worker_code():
    import hashlib

    folder = ROOT / "static"
    worker = (folder / "sw.js").read_text(encoding="utf-8")
    stamp = hashlib.sha256()
    for filename in sorted(folder.glob("*")):
        if filename.suffix in (".js", ".css", ".html", ".webmanifest", ".webp", ".woff2", ".png"):
            stamp.update(filename.read_bytes())
    return worker.replace("shell-8.0.0", "shell-8.0.0-" + stamp.hexdigest()[:12])


@app.get("/sw.js")
def worker():
    response = Response(_worker_code(), mimetype="text/javascript")
    response.headers["Cache-Control"] = "no-cache"
    return response


@app.get("/")
def home():
    return app.send_static_file("index.html")


def demo_diary(uid):
    """Illustrative rows, deliberately marked so prediction excludes them by default."""
    models.add_sample_data(uid, 60)
    day = date.today().isoformat()
    with db.connection() as conn:
        conn.execute(
            "DELETE FROM food_log WHERE user_id=? AND log_date=? AND source='demo'", (uid, day)
        )
    groups = [
        ("08:30", [("Rolled oats (raw)", 65), ("Banana", 110), ("Milk (whole)", 150)]),
        (
            "13:05",
            [("Chicken breast (cooked)", 145), ("White rice (cooked)", 210), ("Broccoli (raw)", 90)],
        ),
        ("16:40", [("Curd (whole milk)", 185), ("Walnuts", 24), ("Apple", 110)]),
    ]
    for time, foods in groups:
        for name, grams in foods:
            food = models.get_food(uid, name)
            if food:
                models.add_log_entry(uid, day, food, grams, time, "demo")


@app.post("/api/access")
def access():
    data = request.get_json()
    mode = data["mode"]
    if mode == "recover":
        recovery.restore(data)
        session.clear()
        return jsonify(message="Password reset. Sign in again.")
    if mode == "demo":
        password = "Demo9" + secrets.token_hex(16)
        uid, errors = auth.register_user("demo_" + secrets.token_hex(8), password, password, "Alex")
        invalid(errors)
        demo_diary(uid)
        planning.examples(uid)
    elif mode == "register":
        uid, errors = auth.register_user(
            data["username"], data["password"], data["confirm"], data["display_name"]
        )
        invalid(errors)
    elif mode == "login":
        user, error = auth.login(data["username"], data["password"])
        if not user:
            raise ValueError(error)
        uid = user["id"]
    else:
        raise ValueError("Choose a sign-in method.")
    session.clear()
    session.update(uid=uid, demo=(mode == "demo"), generation=recovery.generation(uid))
    return jsonify(ok=True)


@app.post("/api/logout")
def logout():
    if session.get("demo") and session.get("uid"):
        with db.connection() as conn:
            conn.execute("DELETE FROM users WHERE id=?", (session["uid"],))
    session.clear()
    return jsonify(ok=True)


@app.get("/api/state")
def state():
    prefs = personal.load(g.uid)
    config = prefs["settings"]
    foods = models.load_foods(g.uid)
    profile = models.get_profile(g.uid)
    return jsonify(
        date=date.today().isoformat(),
        demo=session.get("demo", False),
        profile=profile,
        entries=models.load_log(g.uid),
        foods=foods,
        ai=bool(get_secret("GEMINI_API_KEY")),
        usda=bool(get_secret("USDA_API_KEY")),
        notes=note_count(),
        studio=planning.snapshot(g.uid),
        personal=prefs,
        prices={**PRICES, **config.get("prices", {})},
        pantry=[
            dict(row, price=config.get("prices", {}).get(row["name"], row["price"]))
            for row in meals.pantry(personal.allowed(foods, config), profile["diet_type"])
        ],
        catalog_size=len(catalog.catalog()),
        activities=nutrition_targets.ACTIVITY_LEVELS,
        goals=nutrition_targets.GOALS,
    )


@app.post("/api/tracker")
def tracker():
    return jsonify(message=planning.track(g.uid, request.get_json()))


@app.post("/api/recipe")
def recipe():
    data = request.get_json()
    if data.get("action") == "save":
        return jsonify(message=planning.make_recipe(g.uid, data))
    return jsonify(message=planning.use_recipe(g.uid, data, session.get("demo", False)))


@app.post("/api/log")
def log():
    data = request.get_json()
    entry = data.get("id")
    if data.get("delete"):
        return checked(models.delete_log_entry(g.uid, entry))
    food = models.get_food(g.uid, data["food"])
    if not food:
        raise ValueError("Choose an item in your food library.")
    grams, error = calc.validate_quantity(data["grams"])
    if error:
        raise ValueError(error)
    day = date.fromisoformat(data["date"])
    if not date(1900, 1, 1) <= day <= date.today():
        raise ValueError("Choose a date up to today.")
    time = datetime.strptime(data["time"], "%H:%M").strftime("%H:%M")
    if entry:
        return checked(
            models.update_log_entry(
                g.uid, entry, day.isoformat(), food, grams, time, previous=data.get("previous")
            )
        )
    return checked(
        models.add_log_entry(
            g.uid, day.isoformat(), food, grams, time, "demo" if session.get("demo") else "manual"
        )
    )


@app.post("/api/food")
def food_action():
    data = request.get_json()
    if data.get("delete"):
        return checked(models.delete_food(g.uid, data["original"]))
    foods = models.load_foods(g.uid)
    old = data.get("original", "")
    food, errors = calc.validate_food_inputs(
        data["food_name"],
        data["category"],
        data["calories"],
        data["protein"],
        data["carbs"],
        data["fat"],
        calc.get_food_names(foods),
        old,
        data,
    )
    invalid(errors)
    if old:
        previous = models.get_food(g.uid, old)
        if not previous:
            raise ValueError("This food no longer exists.")
        food.update(source=previous["source"], external_id=previous["external_id"])
        return checked(models.update_food(g.uid, old, food))
    food["source"] = "manual"
    if data.get("barcode"):
        code = packages.barcode(data["barcode"])
        if any(row["source"] == "barcode" and row["external_id"] == code for row in foods):
            raise ValueError("This code is already saved. Open the existing product to edit it.")
        food.update(source="barcode", external_id=code)
    return checked(models.add_food(g.uid, food))


@app.post("/api/barcode")
def barcode():
    if "file" in request.files:
        code = packages.from_photo(request.files["file"].read())
        online = False
    else:
        data = request.get_json()
        code = packages.barcode(data["code"])
        online = data.get("online") is True
    foods = models.load_foods(g.uid)
    existing = next((f for f in foods if f["source"] == "barcode" and f["external_id"] == code), None)
    if existing:
        return jsonify(code=code, saved=existing)
    if online:
        draft, message = packages.lookup(code)
        return jsonify(code=code, draft=draft, message=message)
    return jsonify(code=code)


@app.post("/api/label")
def label():
    data = request.get_json()
    return jsonify(labels.parse(data["text"], data["grams"], int(data.get("column", 0))))


@app.post("/api/meals")
def meal_choices():
    config = personal.load(g.uid)["settings"]
    foods = personal.allowed(models.load_foods(g.uid), config)
    return jsonify(meals.build(foods, models.get_profile(g.uid), request.get_json()))


@app.post("/api/week")
def week_review():
    data = request.get_json()
    end = planning.on_day(data["end"])
    return jsonify(
        weekly.review(
            models.load_log(g.uid),
            planning.snapshot(g.uid),
            models.get_profile(g.uid),
            end,
            data.get("gemini") is True,
        )
    )


@app.post("/api/usda")
def online():
    data = request.get_json()
    if "query" in data:
        if data.get("mode") != "online":
            return jsonify(items=catalog.search(data["query"][:100]))
        return jsonify(items=usda.search_foods(data["query"], get_secret("USDA_API_KEY")))
    record = data["item"]
    if not str(record["external_id"]).isdigit():
        raise ValueError("Choose a USDA result.")
    food, errors = usda.prepare_import(
        record, data["name"], data["category"], data["diet"], models.load_foods(g.uid)
    )
    invalid(errors)
    return checked(models.add_food(g.uid, food))


@app.post("/api/settings")
def settings():
    data = request.get_json()
    if data.get("action") == "create_code":
        if session.get("demo"):
            raise ValueError("Sign in to a personal account.")
        return jsonify(code=recovery.issue(g.uid, data["current"]))
    if "password" in data:
        ok, errors = auth.change_password(g.uid, data["current"], data["password"], data["confirm"])
        invalid(errors)
        with db.connection() as c:
            recovery.revoke(c, g.uid)
        session["generation"] = recovery.generation(g.uid)
        return jsonify(message="Password updated. Previous recovery code invalidated.")
    if data.get("action") == "demo":
        if models.count_log_entries(g.uid, "demo"):
            raise ValueError("Sample meals are already present.")
        demo_diary(g.uid)
        return jsonify(message="Added sample meals.")
    if data.get("action") == "remove":
        return checked(models.delete_demo_entries(g.uid))
    if data.get("action") == "restore":
        return jsonify(message=f"Restored {models.seed_default_foods(g.uid)} foods.")
    checked_settings, errors = calc.validate_settings(
        data["display_name"],
        data["calorie_goal"],
        data["protein_goal"],
        data["carbs_goal"],
        data["fat_goal"],
    )
    invalid(errors)
    if data["diet_type"] not in ["vegetarian", "non_vegetarian", "vegan", "eggetarian"]:
        raise ValueError("Choose a dietary preference.")
    fields = {"diet_type": data["diet_type"]}
    if any(data.get(k) for k in ("age", "weight_kg", "height_cm")):
        fields, errors = nutrition_targets.validate_profile(
            data["age"],
            data["sex"],
            data["height_cm"],
            data["weight_kg"],
            data["activity_level"],
            data["goal"],
            data["diet_type"],
        )
        invalid(errors)
        if fields["age"] < 18:
            raise ValueError("Personalised profile tools are designed for adults.")
        if data.get("preview"):
            suggestion, errors = nutrition_targets.suggest_targets(
                fields["age"],
                fields["sex"],
                fields["height_cm"],
                fields["weight_kg"],
                fields["activity_level"],
                fields["goal"],
            )
            invalid(errors)
            return jsonify(suggestion)
    elif data.get("preview"):
        raise ValueError("Enter age, height and weight for an estimate.")
    if checked_settings["calorie_goal"] < 1200:
        raise ValueError("This app does not support very low energy targets.")
    models.save_profile(g.uid, fields)
    return checked(models.save_settings(g.uid, checked_settings))


@app.get("/api/export/<kind>")
def export(kind):
    text = csv_io.export_foods_csv(g.uid) if kind == "foods" else csv_io.export_log_csv(g.uid)
    return Response(
        text,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=nutritrack.csv"},
    )


@app.post("/api/import/<kind>")
def import_csv(kind):
    rows, error = csv_io.parse_csv_text(request.files["file"].read().decode("utf-8-sig"))
    if error:
        raise ValueError(error)
    if kind == "foods":
        added, skipped, errors = csv_io.import_foods_rows(g.uid, rows)
    else:
        added, errors = csv_io.import_log_rows(g.uid, rows)
        skipped = len(rows) - added
    return jsonify(message=f"Imported {added} rows. Skipped {skipped}. " + " ".join(errors[:2]))


@app.get("/api/insights")
def patterns():
    end = date.fromisoformat(request.args["day"])
    period = int(request.args["period"])
    if period not in (7, 14, 30, 60, 90):
        raise ValueError("Choose a valid period.")
    log = analytics.log_to_dataframe(models.load_log(g.uid))
    subset = analytics.filter_by_dates(log, end - timedelta(days=period - 1), end)
    daily = insights.daily_frame(subset)
    stats = insights.consistency_scores(daily, nutrition_tools.get_targets(models.load_settings(g.uid)))
    rows = [("Logged days", f"{len(daily)} / {period}")]
    if stats:
        unusual, _ = insights.unusual_days(daily)
        rows += [
            ("Within 10% of energy goal", str(stats["calorie_consistency_pct"]) + "%"),
            ("Days at ≥90% of protein goal", stats["protein_met_days"]),
            ("Days above target range", stats["calorie_above_days"]),
            ("Days below target range", stats["calorie_below_days"]),
            ("Unusual days (IQR)", len(unusual) if len(daily) >= 7 else "Need 7 days"),
        ]
    return jsonify(rows=rows)


@app.get("/api/forecast")
def forecast():
    df = analytics.log_to_dataframe(models.load_log(g.uid))
    result = run_pipeline(df, request.args.get("demo") == "yes", as_of=date.today())
    for key in ("dates", "forecast_dates", "test_dates"):
        if key in result:
            result[key] = [day.isoformat() for day in result[key]]
    return jsonify(result)


def context():
    config = personal.load(g.uid)["settings"]
    return dict(
        prefs=config,
        log_df=analytics.log_to_dataframe(models.load_log(g.uid)),
        today=date.today(),
        diet_type=models.get_profile(g.uid)["diet_type"],
        foods=models.load_foods(g.uid),
        settings=models.load_settings(g.uid),
    )


@app.get("/api/ideas")
def ideas():
    ctx = context()
    targets = nutrition_tools.get_targets(ctx["settings"])
    totals = nutrition_tools.today_totals(ctx["log_df"], ctx["today"])
    gap = nutrition_tools.remaining_nutrients(totals, targets)
    focus = request.args.get("focus") or recommendation_engine.neediest_macro(gap, targets)
    args = (personal.allowed(ctx["foods"], ctx["prefs"]), gap, ctx["diet_type"], focus)
    return jsonify(
        singles=recommendation_engine.rank_foods_for_remaining(*args, limit=8),
        combos=recommendation_engine.suggest_combinations(*args),
        gap=gap,
        focus=focus,
    )


@app.post("/api/ask")
def ask():
    data = request.get_json()
    return jsonify(coach.reply(data, context()))


@app.post("/api/check")
def check():
    client, message = create_llm_client()
    if not client:
        raise ValueError(message)
    client.generate("Connection test", "Reply with OK.")
    return jsonify(message=f"Gemini answered the test using {client.model}.", model=client.model)


@app.post("/api/photo")
def photo():
    return jsonify(scanner.identify(request.files["file"].read()))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    from waitress import serve

    from services import maintenance

    maintenance.start()

    port = int(os.getenv("NT_PORT", "8501"))
    if not os.getenv("NT_NO_BROWSER"):
        Timer(1.5, lambda: webbrowser.open(f"http://127.0.0.1:{port}")).start()
    print(f"NutriTrack is running on http://127.0.0.1:{port}", flush=True)
    serve(app, host=os.getenv("NT_HOST", "127.0.0.1"), port=port, threads=6)
