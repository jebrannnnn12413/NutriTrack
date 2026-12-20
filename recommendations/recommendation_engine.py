"""Rank foods and servings against remaining nutrient targets."""

from modules.food_data import diet_allows

DENSITY_CAP = {"protein": 15.0, "carbs": 25.0, "fat": 11.0}
FOCUS_NUTRIENTS = ["protein", "carbs", "fat"]
MIN_COMBINATION_COVERAGE = 0.25
AVOID_CATEGORIES = ("Snacks & Fast Food", "Oils & Fats")


def serving_nutrients(food):
    """Nutrients in one typical serving of the food. Returns a dictionary."""
    serving = food.get("serving_g") or 100.0
    factor = serving / 100
    return {
        "serving_g": serving,
        "calories": food["calories"] * factor,
        "protein": food["protein"] * factor,
        "carbs": food["carbs"] * factor,
        "fat": food["fat"] * factor,
    }


def rank_foods_for_remaining(
    foods, remaining, diet_type, focus="protein", limit=5, avoid_categories=AVOID_CATEGORIES
):
    """
    foods: list of food dictionaries.  remaining: {"calories", "protein", "carbs", "fat"} still needed today.
    A food is only considered if it matches the diet and one serving fits in the remaining calories.
    Foods in the categories listed in avoid_categories (fast food, snacks, oils) are not suggested.
    Score = 70% how much of the remaining focus nutrient one serving covers + 30% how dense it is per calorie.
    Returns a list of dictionaries, best first (empty if nothing is needed or nothing fits).
    """
    if focus not in FOCUS_NUTRIENTS:
        focus = "protein"
    needed = remaining.get(focus, 0)
    if remaining.get("calories", 0) <= 0 or needed <= 0:
        return []

    ranked = []
    for food in foods:
        if food["food_name"].lower() in ("chicken breast (raw)", "rohu fish (raw)", "white rice (raw)"):
            continue
        if not diet_allows(diet_type, food.get("diet_type", "non_vegetarian")):
            continue
        if food.get("category", "") in avoid_categories:
            continue
        serving = serving_nutrients(food)
        value = serving[focus]
        if serving["calories"] > remaining["calories"] or value < 1 or value < 0.05 * needed:
            continue
        coverage = min(1.0, value / needed)
        density = min(1.0, (value / max(serving["calories"], 1) * 100) / DENSITY_CAP[focus])
        score = 0.7 * coverage + 0.3 * density
        reason = (
            str(round(value))
            + " g "
            + focus
            + " ("
            + str(round(coverage * 100))
            + "% of your remaining "
            + str(round(needed))
            + " g) for "
            + str(round(serving["calories"]))
            + " kcal in a "
            + str(round(serving["serving_g"]))
            + " g serving"
        )
        ranked.append(
            {
                "food_name": food["food_name"],
                "category": food.get("category", ""),
                "serving_g": round(serving["serving_g"]),
                "calories": round(serving["calories"], 1),
                "protein": round(serving["protein"], 1),
                "carbs": round(serving["carbs"], 1),
                "fat": round(serving["fat"], 1),
                "score": round(score, 3),
                "reason": reason,
            }
        )
    ranked.sort(key=_by_score, reverse=True)
    return ranked[:limit]


def _by_score(item):
    return item["score"]


def suggest_combinations(
    foods,
    remaining,
    diet_type,
    focus="protein",
    max_items=3,
    limit=3,
    avoid_categories=AVOID_CATEGORIES,
):
    """
    Build small food combinations (up to max_items foods, from different categories) that together cover as much of the
    remaining focus nutrient as possible without going over the remaining calories.
    Method (greedy search): start from each of the best single foods, then keep adding the food that gives the most
    extra focus nutrient per calorie, until about 90% of the need is covered or nothing else fits.
    Every food (including the first) must add at least 10% of the need, and a meal idea must cover at least 25% of it.
    Returns a list of dictionaries: items, totals, coverage (0 to 1), reason. Best combination first.
    """
    if focus not in FOCUS_NUTRIENTS:
        focus = "protein"
    needed = remaining.get(focus, 0)
    budget = remaining.get("calories", 0)
    if budget <= 0 or needed <= 0:
        return []

    candidates = rank_foods_for_remaining(foods, remaining, diet_type, focus, 12, avoid_categories)
    combinations = []
    seen = []
    for seed in candidates[:6]:
        if seed[focus] < 0.1 * needed:
            continue
        chosen = [seed]
        totals = {
            "calories": seed["calories"],
            "protein": seed["protein"],
            "carbs": seed["carbs"],
            "fat": seed["fat"],
        }
        while len(chosen) < max_items and totals[focus] < 0.9 * needed:
            best = None
            best_value = 0.0
            used_categories = [item["category"] for item in chosen]
            for item in candidates:
                if item in chosen or item["category"] in used_categories:
                    continue
                if totals["calories"] + item["calories"] > budget:
                    continue
                gain = min(needed, totals[focus] + item[focus]) - min(needed, totals[focus])
                if gain < 0.1 * needed:
                    continue
                value = gain / max(item["calories"], 1)
                if value > best_value:
                    best, best_value = item, value
            if best is None:
                break
            chosen.append(best)
            for key in totals:
                totals[key] = totals[key] + best[key]

        key = sorted(item["food_name"] for item in chosen)
        if key in seen:
            continue
        seen.append(key)
        coverage = min(1.0, totals[focus] / needed)
        if coverage < MIN_COMBINATION_COVERAGE:
            continue
        score = coverage - 0.1 * totals["calories"] / budget
        names = " + ".join(item["food_name"] for item in chosen)
        reason = (
            names
            + " together give "
            + str(round(totals[focus]))
            + " g "
            + focus
            + " ("
            + str(round(coverage * 100))
            + "% of your remaining "
            + str(round(needed))
            + " g) for "
            + str(round(totals["calories"]))
            + " kcal of your remaining "
            + str(round(budget))
            + " kcal"
        )
        combinations.append(
            {
                "items": chosen,
                "totals": {k: round(v, 1) for k, v in totals.items()},
                "coverage": round(coverage, 3),
                "score": score,
                "reason": reason,
            }
        )
    combinations.sort(key=_by_score, reverse=True)
    return combinations[:limit]


PROTEIN_PRIORITY_SHARE = 0.15


def neediest_macro(remaining, targets):
    """
    The nutrient to focus on when the user chooses "Automatic".
    Protein is the usual priority, so it is chosen while at least 15% of the protein target is still missing.
    Otherwise the macro (carbs or fat) with the bigger share of its target still to eat is chosen.
    """

    def share(key):
        return max(remaining.get(key, 0), 0) / targets[key] if targets.get(key, 0) > 0 else 0.0

    if share("protein") >= PROTEIN_PRIORITY_SHARE:
        return "protein"
    if share("carbs") >= share("fat"):
        return "carbs"
    return "fat"
