"""Review and save guided plans, corrections and account-specific insights."""

import json
import re
from datetime import date
from importlib.util import find_spec
from pathlib import Path

from flask import Blueprint, g, jsonify, request

from ai import coach, config, search
from database import db, models, personal, planning
from modules.patterns import describe
from recommendations import adaptive, meals
from services.quicklog import names_for, normalize, parse
from vision import indian

blueprint = Blueprint("studio8", __name__)


@blueprint.post("/api/adapt")
def adapt():
    data = request.get_json()
    return jsonify(
        adaptive.menu(
            models.load_foods(g.uid),
            models.get_profile(g.uid),
            personal.load(g.uid),
            models.load_log(g.uid),
            planning.snapshot(g.uid)["plans"],
            data,
        )
    )


@blueprint.post("/api/schedule")
def schedule():
    data = request.get_json()
    plans = data["plans"]
    if not isinstance(plans, list) or not 1 <= len(plans) <= 28:
        raise ValueError("Choose 1 to 28 meals.")
    config = personal.load(g.uid)["settings"]
    foods = personal.allowed(models.load_foods(g.uid), config)
    eligible = {x["name"] for x in meals.pantry(foods, models.get_profile(g.uid)["diet_type"])}
    library = {x["food_name"]: x for x in foods}
    prices = {**adaptive.DEFAULTS, **config.get("prices", {})}
    budget = planning.number(data["budget"], 1, 100000)
    with db.connection() as c:
        c.execute("BEGIN IMMEDIATE")
        for plan in plans:
            day = planning.on_day(plan["day"], future=True)
            meal = plan["meal"]
            if day < date.today().isoformat() or meal not in planning.TIMES:
                raise ValueError("Check the plan dates and meal slots.")
            booked = [
                dict(meal=r[0], ingredients=json.loads(r[1]))
                for r in c.execute(
                    "SELECT meal,ingredients FROM plans WHERE uid=? AND day=?", (g.uid, day)
                )
            ]
            logged = [
                models.entry_from_row(r)
                for r in c.execute(
                    "SELECT * FROM food_log WHERE user_id=? AND log_date=?", (g.uid, day)
                )
            ]
            if any(r["meal"] == meal for r in booked) or any(
                adaptive.slot(x["time"]) == meal for x in logged
            ):
                raise ValueError(f"{meal} on {day} is already filled. Rebuild the preview.")
            ingredients = plan["ingredients"]
            if not 1 <= len(ingredients) <= 5:
                raise ValueError("Check the ingredient list.")
            items = []
            for part in ingredients:
                name = part["name"]
                if name not in eligible or name not in prices:
                    raise ValueError("This ingredient is no longer available. Refresh your plan.")
                food = library[name]
                items.append(
                    dict(
                        name=name,
                        grams=planning.number(part["grams"], 0.1, 5000),
                        category=food["category"],
                        **{k: food[k] for k in planning.KEYS},
                    )
                )
            _, _, spent, _ = adaptive.totals(logged, booked + [dict(ingredients=items)], prices)
            if spent > budget or adaptive.totals([], [dict(ingredients=items)], prices)[2] > config.get(
                "budget", budget
            ):
                raise ValueError(
                    "Your selection exceeds the current budget. Swap a meal or adjust the budget."
                )
            title = " & ".join(item["name"].split(" (")[0] for item in items)[:60]
            c.execute(
                "INSERT INTO plans(uid,day,meal,name,ingredients) VALUES(?,?,?,?,?)",
                (g.uid, day, meal, title, json.dumps(items)),
            )
    return jsonify(message=f"Scheduled {len(plans)} meals.")


@blueprint.get("/api/patterns")
def patterns():
    return jsonify(describe(models.load_log(g.uid), planning.on_day(request.args["end"])))


@blueprint.post("/api/revise")
def revise():
    data = request.get_json()
    prefs = personal.load(g.uid)
    entries = models.load_log(g.uid)
    text = data["text"][:500]
    if not re.search(r"breakfast|lunch|dinner|snacks?|nashta|raat|दोपहर|रात|नाश्ता", text, re.I):
        raise ValueError("Include a meal, for example “Change yesterday’s lunch to 3 rotis”.")
    if re.search(
        r"tomorrow|next |last (week|month)|monday|tuesday|wednesday|thursday|friday|saturday|sunday|\d{4}-",
        text,
        re.I,
    ):
        raise ValueError("Use today or yesterday, or edit another date in the diary.")
    result = parse(
        dict(text=text, date=date.today().isoformat()),
        models.load_foods(g.uid),
        prefs["portions"],
        entries,
    )
    if len(result["items"]) != 1:
        raise ValueError("Change one food at a time, including its amount.")
    item = result["items"][0]
    slot = adaptive.slot(result["time"])
    options = [r for r in entries if r["date"] == result["date"] and adaptive.slot(r["time"]) == slot]
    if not options:
        raise ValueError("That meal has no entries to change. Use Log food instead.")
    options.sort(key=lambda r: r["food_name"] != item["name"])
    return jsonify(items=options, change=item, meal=slot)


@blueprint.post("/api/menu")
def menu():
    data = request.get_json()
    text = str(data["text"])[:5000]
    foods = models.load_foods(g.uid)
    catalog = {f["food_name"]: f for f in foods}
    names = names_for(foods)
    diet = models.get_profile(g.uid)["diet_type"]
    allowed = {
        f["food_name"]
        for f in personal.allowed(foods, personal.load(g.uid)["settings"])
        if meals.diet_allows(diet, f["diet_type"])
    }
    lines = []
    missing = []
    for line in text.splitlines()[:60]:
        original = line.strip()[:150]
        if not original:
            continue
        clean = normalize(original)
        price = re.search(r"(?:₹\s*|rs\.?\s*|inr\s*|\s)(\d{1,5}(?:\.\d{1,2})?)\s*$", clean)
        if price:
            clean = clean[: price.start()].strip()
        matches = sorted(
            (n for n in names if (" " + n + " ") in (" " + clean + " ")), key=len, reverse=True
        )
        if not matches:
            missing.append(original)
            continue
        name = names[matches[0]]
        food = catalog[name]
        grams = food.get("serving_g") or 100
        lines.append(
            dict(
                line=original,
                food=name,
                grams=grams,
                price=float(price[1]) if price else None,
                allowed=name in allowed,
            )
        )
    return jsonify(lines=lines, missing=missing, allowed=sorted(allowed))


@blueprint.get("/api/health")
def diagnostics():
    with db.connection() as c:
        version = c.execute("PRAGMA user_version").fetchone()[0]
        dbok = c.execute("PRAGMA quick_check(1)").fetchone()[0] == "ok"
    return jsonify(
        database=dbok,
        schema=version,
        notes=search.note_count(),
        model=config.get_secret("GEMINI_MODEL", config.DEFAULT_GEMINI_MODEL),
        key=bool(config.get_secret("GEMINI_API_KEY")),
        models={
            m: find_spec(m) is not None
            for m in ["onnxruntime", "transformers", "sentence_transformers", "faiss", "torch"]
        },
        indian=indian.weights()[2] if indian.MODEL.exists() else None,
    )


@blueprint.post("/api/probe")
def probe():
    check = coach.reply(
        {"question": "Which foods contain iron?", "cloud": True},
        {"settings": {}, "foods": [], "today": date.today().isoformat(), "prefs": {}},
    )
    return jsonify(
        provider=check["provider"],
        model=check.get("model"),
        reason=check.get("fallback"),
        content=check["content"][:450],
    )


@blueprint.post("/api/updates")
def updates():
    import os
    import subprocess

    root = Path(__file__).resolve().parents[1]
    if request.remote_addr not in ("127.0.0.1", "::1") or not (root / ".git").is_dir():
        return jsonify(message="Use Update-NutriTrack.bat on your connected computer.", update=False)

    def read(*args):
        return subprocess.run(
            ["git", *args],
            cwd=root,
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"},
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=12,
        ).stdout.strip()

    try:
        if (
            read("remote", "get-url", "origin").removesuffix(".git")
            != "https://github.com/jebrannnnn12413/NutriTrack"
        ):
            return jsonify(message="Check the origin in your local repository.", update=False)
        local = read("rev-parse", "HEAD")
        remote = read("ls-remote", "--exit-code", "origin", "refs/heads/main").split()[0]
    except (OSError, subprocess.SubprocessError, IndexError):
        return jsonify(
            message="Could not reach GitHub. Use the Windows updater to sign in.", update=False
        )
    changed = local != remote
    return jsonify(
        update=changed,
        message="GitHub has a different revision. Close Studio and run Update-NutriTrack.bat."
        if changed
        else "You have the latest commit.",
    )


@blueprint.route("/api/activity", methods=["GET", "POST"])
def activity():
    with db.connection() as c:
        if request.method == "POST":
            rows = request.get_json()["rows"]
            if not isinstance(rows, list) or not 1 <= len(rows) <= 366:
                raise ValueError("Review between 1 and 366 days.")
            for r in rows:
                day = planning.on_day(r["date"])

                def value(k, limit):
                    return None if r.get(k) in (None, "") else planning.number(r[k], 0, limit)

                steps, minutes, sleep = (
                    value("steps", 200000),
                    value("minutes", 1440),
                    value("sleep", 24),
                )
                if steps is None and minutes is None and sleep is None:
                    raise ValueError("Enter steps, active minutes or sleep.")
                if steps is not None and not steps.is_integer():
                    raise ValueError("Use a whole number of steps.")
                c.execute(
                    """INSERT INTO activity(uid,day,steps,minutes,sleep) VALUES(?,?,?,?,?)
                ON CONFLICT(uid,day) DO UPDATE SET steps=COALESCE(excluded.steps,steps), minutes=COALESCE(excluded.minutes,minutes), sleep=COALESCE(excluded.sleep,sleep)""",
                    (g.uid, day, steps, minutes, sleep),
                )
        return jsonify(
            rows=[
                dict(x)
                for x in c.execute(
                    "SELECT day,steps,minutes,sleep FROM activity WHERE uid=? ORDER BY day DESC LIMIT 90",
                    (g.uid,),
                )
            ]
        )
