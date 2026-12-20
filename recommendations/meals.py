"""Build single-serving meals from foods in the user's kitchen."""

from itertools import combinations, product

from ai import structured
from database.planning import number
from modules.food_data import diet_allows

# Example rupees per 100 g as prepared. Users can replace these in the pantry.
GROUPS = {
    "Base": {
        "Roti (cooked)": 15,
        "White rice (cooked)": 5,
        "Brown rice (cooked)": 8,
        "Poha (cooked)": 10,
        "Dosa (plain)": 20,
        "Idli (steamed)": 18,
        "Potato (boiled)": 5,
        "Pasta (cooked)": 12,
        "Whole wheat bread": 14,
        "White bread": 12,
    },
    "Main": {
        "Rajma (boiled)": 12,
        "Dal (cooked)": 10,
        "Chole (boiled)": 11,
        "Paneer": 44,
        "Egg (boiled)": 16,
        "Chicken breast (cooked)": 42,
        "Salmon (cooked)": 160,
    },
    "Side": {"Tomato (raw)": 5, "Broccoli (raw)": 20, "Spinach (raw)": 7},
    "Bowl": {"Curd (whole milk)": 9, "Milk (whole)": 7, "Rolled oats (raw)": 18},
    "Fruit": {"Banana": 7, "Apple": 18, "Orange": 12, "Mango": 15},
    "Topping": {"Almonds": 85, "Walnuts": 105, "Peanut butter": 35},
}
GROUP_BY_NAME = {food: group for group, items in GROUPS.items() for food in items}
PROMPT = """You are designing one meal. Choose the best candidate index for the stated target, budget
and preference. Return {"index":0,"name":"short dish name","method":"two short preparation sentences"}.
Use only that option's ingredients as prepared. Do not add condiments or other ingredients.
Do not use digits, nutrient claims, price claims, measurements or serving sizes in either text field."""


def pantry(foods, diet):
    rows = []
    for f in foods:
        if not diet_allows(diet, f["diet_type"]) or f["calories"] <= 0:
            continue
        name = f["food_name"]
        if name in {
            "White rice (raw)",
            "Chicken breast (raw)",
            "Rohu fish (raw)",
            "Soya chunks (dry)",
            "Ghee",
        }:
            continue
        group = GROUP_BY_NAME.get(name, "Other")
        rows.append(dict(name=name, group=group, price=GROUPS.get(group, {}).get(name)))
    return rows


def combinations_for(groups):
    for left, right in (
        ("Base", "Main"),
        ("Main", "Side"),
        ("Base", "Side"),
        ("Bowl", "Fruit"),
        ("Bowl", "Topping"),
        ("Fruit", "Topping"),
        ("Other", "Base"),
        ("Other", "Main"),
    ):
        yield from product(groups[left], groups[right])
    yield from combinations(groups["Bowl"], 2)
    yield from combinations(groups["Other"], 2)
    yield from product(groups["Base"], groups["Main"], groups["Side"])
    yield from product(groups["Bowl"], groups["Fruit"], groups["Topping"])


def portions(food):
    name = food["food_name"]
    if name == "Egg (boiled)":
        return (50, 100, 150)
    if name == "Roti (cooked)":
        return (40, 80, 120)
    portion = min(250, max(10, food.get("serving_g") or 100))
    return tuple(round(portion * m) for m in (0.5, 1, 1.5, 2))


def best_portion(names, by_name, prices, target, budget, preference):
    foods = [by_name[n] for n in names]
    sizes = [portions(f) for f in foods]
    if len(foods) == 3:
        sizes[-1] = sizes[-1][:2]
    best = None
    for weights in product(*sizes):
        cost = round(sum(g * prices[n] for n, g in zip(names, weights)) / 100, 2)
        if cost > budget:
            continue

        def total(key):
            return round(sum(round(g * f[key] / 100, 1) for g, f in zip(weights, foods)), 1)

        calories = total("calories")
        distance = abs(calories - target) / target
        if distance > 0.20:
            continue
        protein = total("protein")
        score = distance + cost / budget * (0.45 if preference == "cost" else 0.03)
        if preference == "protein":
            score -= min(protein, 50) / 130
        if len(names) == 3:
            score -= 0.035
        if best and score >= best[0]:
            continue
        items = [dict(name=n, grams=g) for n, g in zip(names, weights)]
        title = " & ".join(n.split(" (")[0] for n in names)[:60]
        best = (
            score,
            dict(
                name=title,
                ingredients=items,
                calories=calories,
                protein=protein,
                carbs=total("carbs"),
                fat=total("fat"),
                cost=cost,
            ),
        )
    return best


def shortlist(groups, by_name, prices, target, budget, preference):
    choices = []
    for names in combinations_for(groups):
        candidate = best_portion(names, by_name, prices, target, budget, preference)
        if candidate:
            choices.append(candidate)
    ranked = sorted(choices, key=lambda x: x[0])
    # Keep variations on the same base and main from filling every slot.
    unique = {}
    for _, choice in ranked:
        key = tuple(i["name"] for i in choice["ingredients"][:2])
        unique.setdefault(key, choice)
    return list(unique.values())[:10]


def build(foods, profile, data):
    target = number(data["target"], 100, 2000)
    budget = number(data["budget"], 1, 10000)
    preference = data.get("focus", "balanced")
    if preference not in ("balanced", "protein", "cost"):
        raise ValueError("Choose a meal preference.")
    options = {row["name"]: row["group"] for row in pantry(foods, profile["diet_type"])}
    selected = data["prices"]
    if (
        not isinstance(selected, dict)
        or not 2 <= len(selected) <= 50
        or not selected.keys() <= options.keys()
    ):
        raise ValueError("Choose 2 to 50 available foods that match your dietary preference.")
    prices = {name: number(price, 0, 100000) for name, price in selected.items()}
    by_name = {f["food_name"]: f for f in foods}
    groups = {k: [] for k in [*GROUPS, "Other"]}
    for name in prices:
        groups[options[name]].append(name)

    top = shortlist(groups, by_name, prices, target, budget, preference)
    if not top:
        raise ValueError(
            "No meal fits the budget and calorie range. Try more ingredients or adjust the limits."
        )
    result = dict(provider="local", meals=top[:3])
    if data.get("gemini") is True:

        def validate(reply):
            idx = reply["index"]
            if type(idx) is not int or not 0 <= idx < len(top):
                raise ValueError
            chosen = top[idx]
            meal = dict(
                chosen,
                name=structured.sentence(reply["name"], 60),
                method=structured.sentence(reply["method"]),
            )
            return dict(meals=[meal] + [c for c in top if c != chosen][:2])

        payload = dict(
            target_kcal=target,
            budget_inr=budget,
            preference=preference,
            candidates=[dict(index=i, **row) for i, row in enumerate(top)],
        )
        structured.generate(result, PROMPT, payload, validate)
    return result
