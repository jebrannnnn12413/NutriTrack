"""Compose daily menus from portions in the diary owner's food library."""

from collections import Counter
from datetime import date, timedelta

from database import personal, planning
from recommendations import meals

SHARE = dict(Breakfast=0.25, Lunch=0.32, Snack=0.12, Dinner=0.31)
DEFAULTS = {name: value for group in meals.GROUPS.values() for name, value in group.items()}
PAIRS = {
    "Breakfast": [("Bowl", "Fruit"), ("Bowl", "Topping"), ("Base", "Main")],
    "Lunch": [("Base", "Main"), ("Main", "Side")],
    "Snack": [("Fruit", "Topping"), ("Bowl", "Fruit"), ("Bowl", "Topping")],
    "Dinner": [("Base", "Main"), ("Main", "Side")],
}


def slot(time):
    hour = int(time.split(":")[0])
    return list(SHARE)[sum(hour >= x for x in (11, 15, 18))]


def totals(entries, plans, prices):
    energy = sum(x["calories"] for x in entries)
    protein = sum(x["protein"] for x in entries)
    amounts = [(x["food_name"], x["quantity"]) for x in entries]
    for plan in plans:
        for x in plan["ingredients"]:
            energy += x["grams"] * x["calories"] / 100
            protein += x["grams"] * x["protein"] / 100
            amounts.append((x["name"], x["grams"]))
    known = sum(prices[n] * g / 100 for n, g in amounts if n in prices)
    return energy, protein, round(known, 2), sum(n not in prices for n, _ in amounts)


def menu(foods, profile, prefs, entries, plans, data):
    start = date.fromisoformat(planning.on_day(data["start"], future=True))
    if start < date.today() or (start - date.today()).days > 365:
        raise ValueError("Choose today or a date within the next year.")
    count = int(planning.number(data.get("days", 1), 1, 7))
    limit = planning.number(data.get("budget", 300), 1, 100000)
    focus = data.get("focus", "balanced")
    if focus not in ("cost", "balanced", "protein"):
        raise ValueError("Check the priority.")
    settings = prefs["settings"]
    prices = {**DEFAULTS, **settings.get("prices", {})}
    inventory = personal.allowed(foods, settings)
    pantry = meals.pantry(inventory, profile["diet_type"])
    allowed = set(data["stock"]) if "stock" in data else set(prices)
    by_name = {x["food_name"]: x for x in inventory}
    groups = {k: [] for k in meals.GROUPS}
    for x in pantry:
        name = x["name"]
        if x["group"] in groups and name in allowed and name in prices:
            groups[x["group"]].append(name)
    learned = Counter(
        (slot(r["time"]), r["food_name"])
        for r in entries
        if r["date"] >= (date.today() - timedelta(days=30)).isoformat()
    )
    likes = [x.strip().casefold() for x in settings.get("likes", "").split(",") if x.strip()]
    seen = Counter()
    days = []
    cache = {}
    for offset in range(count):
        day = (start + timedelta(days=offset)).isoformat()
        logged = [x for x in entries if x["date"] == day]
        booked = [x for x in plans if x["day"] == day]
        taken = {slot(r["time"]) for r in logged} | {p["meal"] for p in booked}
        free = [m for m in SHARE if m not in taken]
        if data.get("remaining") and offset == 0 and day == date.today().isoformat():
            now = slot(str(data.get("time", "00:00")))
            free = [m for m in free if list(SHARE).index(m) >= list(SHARE).index(now)]
        energy, protein, spent, unknown = totals(logged, booked, prices)
        choices = []
        projected = energy
        cost = spent
        for i, meal in enumerate(free):
            remaining = profile["calorie_target"] - projected
            if remaining < 100 or cost >= limit:
                break
            share = SHARE[meal] / sum(SHARE[k] for k in free[i:])
            target = max(100, min(profile["calorie_target"] * SHARE[meal] * 1.25, remaining * share))
            budget = min(limit - cost, settings.get("budget", limit), (limit - cost) * share * 1.3)
            if budget < 1:
                continue
            key = (meal, round(target), round(budget, 2))
            if key not in cache:
                options = []
                for left, right in PAIRS[meal]:
                    for a in groups[left]:
                        for b in groups[right]:
                            found = meals.best_portion([a, b], by_name, prices, target, budget, focus)
                            if not found:
                                continue
                            _, plan = found
                            if plan["cost"] > budget:
                                continue
                            affinity = sum(min(learned[meal, n], 8) for n in (a, b))
                            favourite = any(t in n.casefold() for t in likes for n in (a, b))
                            options.append((plan, affinity, favourite))
                cache[key] = options

            def rank(row):
                plan, affinity, favourite = row
                gap = max(0, profile["protein_target"] - protein)
                score = abs(plan["calories"] - target) / target
                score += plan["cost"] / max(budget, 1) * (0.56 if focus == "cost" else 0.08)
                score -= min(plan["protein"], gap) * (0.018 if focus == "protein" else 0.004)
                score += seen[plan["name"]] * 0.25 + sum(
                    seen[x["name"]] * 0.032 for x in plan["ingredients"]
                )
                return score - affinity * 0.006 - favourite * 0.08

            ranked = sorted((x for x in cache[key] if x[0]["cost"] <= budget), key=rank)
            if not ranked:
                continue
            item, affinity, fav = ranked[0]
            why = (
                "Includes a favourite"
                if fav
                else "Matches your recent meals"
                if affinity
                else "Fits this meal’s budget"
            )
            choices.append(dict(item, meal=meal, reason=why, alternatives=[x[0] for x in ranked[1:5]]))
            seen[item["name"]] += 1
            seen.update(x["name"] for x in item["ingredients"])
            projected += item["calories"]
            protein += item["protein"]
            cost = round(cost + item["cost"], 2)
        days.append(
            dict(
                day=day,
                choices=choices,
                occupied=sorted(taken),
                existing=round(energy),
                spent=spent,
                missing=unknown,
                open=free,
            )
        )
    return dict(days=days, budget=limit, goal=profile["calorie_target"])
