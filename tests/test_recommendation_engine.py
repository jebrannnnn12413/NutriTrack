from recommendations import recommendation_engine as engine

FOODS = [
    {
        "food_name": "Paneer",
        "calories": 296,
        "protein": 18.3,
        "carbs": 3.4,
        "fat": 22.8,
        "diet_type": "vegetarian",
        "serving_g": 100,
    },
    {
        "food_name": "Chicken breast",
        "calories": 165,
        "protein": 31.0,
        "carbs": 0.0,
        "fat": 3.6,
        "diet_type": "non_vegetarian",
        "serving_g": 120,
    },
    {
        "food_name": "Egg",
        "calories": 155,
        "protein": 12.6,
        "carbs": 1.1,
        "fat": 10.6,
        "diet_type": "eggetarian",
        "serving_g": 50,
    },
    {
        "food_name": "Dal",
        "calories": 118,
        "protein": 6.5,
        "carbs": 16.0,
        "fat": 3.0,
        "diet_type": "vegetarian",
        "serving_g": 150,
    },
    {
        "food_name": "Soya chunks",
        "calories": 345,
        "protein": 52.0,
        "carbs": 33.0,
        "fat": 0.5,
        "diet_type": "vegan",
        "serving_g": 30,
    },
    {
        "food_name": "Apple",
        "calories": 52,
        "protein": 0.3,
        "carbs": 13.8,
        "fat": 0.2,
        "diet_type": "vegan",
        "serving_g": 150,
    },
]
REMAINING = {"calories": 500, "protein": 30, "carbs": 60, "fat": 20}


def names(results):
    return [item["food_name"] for item in results]


def test_diet_filter():
    vegetarian = names(engine.rank_foods_for_remaining(FOODS, REMAINING, "vegetarian", "protein", 10))
    assert "Chicken breast" not in vegetarian and "Egg" not in vegetarian and "Paneer" in vegetarian
    assert "Egg" in names(
        engine.rank_foods_for_remaining(FOODS, REMAINING, "eggetarian", "protein", 10)
    )
    vegan = names(engine.rank_foods_for_remaining(FOODS, REMAINING, "vegan", "protein", 10))
    assert "Paneer" not in vegan and "Soya chunks" in vegan
    assert "Chicken breast" in names(
        engine.rank_foods_for_remaining(FOODS, REMAINING, "non_vegetarian", "protein", 10)
    )


def test_ranking_prefers_foods_that_cover_the_remaining_protein():
    results = engine.rank_foods_for_remaining(FOODS, REMAINING, "non_vegetarian", "protein", 10)
    assert results[0]["food_name"] == "Chicken breast"
    assert results[0]["score"] >= results[-1]["score"]
    assert "Apple" not in names(results)


def test_a_serving_must_fit_in_the_remaining_calories():
    small = engine.rank_foods_for_remaining(
        FOODS, {"calories": 120, "protein": 30, "carbs": 60, "fat": 20}, "non_vegetarian", "protein", 10
    )
    # servings: paneer 296 kcal, chicken 198, dal 177 (too big for 120 kcal); egg 78 and soya chunks 104 fit
    assert (
        "Paneer" not in names(small)
        and "Chicken breast" not in names(small)
        and "Dal" not in names(small)
    )
    assert "Egg" in names(small) and "Soya chunks" in names(small)


def test_nothing_is_recommended_when_nothing_is_needed():
    assert (
        engine.rank_foods_for_remaining(
            FOODS, {"calories": 0, "protein": 30, "carbs": 60, "fat": 20}, "vegan"
        )
        == []
    )
    assert (
        engine.rank_foods_for_remaining(
            FOODS, {"calories": 500, "protein": 0, "carbs": 60, "fat": 20}, "vegan"
        )
        == []
    )
    assert engine.rank_foods_for_remaining([], REMAINING, "vegan") == []


def test_reason_and_numbers_describe_one_serving():
    paneer = [
        item
        for item in engine.rank_foods_for_remaining(FOODS, REMAINING, "vegetarian", "protein", 10)
        if item["food_name"] == "Paneer"
    ][0]
    assert paneer["serving_g"] == 100 and paneer["calories"] == 296.0 and paneer["protein"] == 18.3
    assert (
        "18 g protein" in paneer["reason"]
        and "61%" in paneer["reason"]
        and "100 g serving" in paneer["reason"]
    )


def test_other_focus_nutrients_and_unknown_focus():
    carbs = engine.rank_foods_for_remaining(FOODS, REMAINING, "vegan", "carbs", 3)
    assert carbs[0]["food_name"] in ("Soya chunks", "Apple")
    assert engine.rank_foods_for_remaining(
        FOODS, REMAINING, "vegan", "nonsense", 3
    ) == engine.rank_foods_for_remaining(FOODS, REMAINING, "vegan", "protein", 3)


def test_missing_serving_size_defaults_to_100_grams():
    food = dict(FOODS[0])
    food.pop("serving_g")
    assert engine.serving_nutrients(food)["serving_g"] == 100.0


def food(name, category, calories, protein, carbs, fat, diet="vegetarian", serving=100):
    return {
        "food_name": name,
        "category": category,
        "calories": calories,
        "protein": protein,
        "carbs": carbs,
        "fat": fat,
        "diet_type": diet,
        "serving_g": serving,
    }


COMBO_FOODS = [
    food("Paneer", "Dairy", 296, 18.3, 3.4, 22.8),
    food("Soya chunks", "Pulses", 345, 52.0, 33.0, 0.5, "vegan", 30),
    food("Chicken breast", "Meat", 165, 31.0, 0.0, 3.6, "non_vegetarian", 120),
    food("Rajma", "Pulses", 127, 8.7, 22.8, 0.5, "vegan", 150),
    food("Curd", "Dairy", 61, 3.5, 4.7, 3.3, "vegetarian", 150),
    food("Almonds", "Nuts", 579, 21.2, 21.6, 49.9, "vegan", 25),
    food("Apple", "Fruits", 52, 0.3, 13.8, 0.2, "vegan", 150),
    food("Protein bar", "Snacks & Fast Food", 400, 30.0, 40.0, 12.0, "vegetarian", 60),
    food("Spinach", "Vegetables", 23, 3.9, 3.6, 0.4, "vegan", 80),
]


def test_combinations_respect_the_calorie_budget_diet_and_variety():
    remaining = {"calories": 450, "protein": 40, "carbs": 80, "fat": 30}
    combos = engine.suggest_combinations(COMBO_FOODS, remaining, "vegetarian", "protein", 3, 3)
    assert len(combos) >= 1
    seen = []
    for combo in combos:
        items = combo["items"]
        names_in = sorted(item["food_name"] for item in items)
        assert names_in not in seen
        seen.append(names_in)
        assert combo["totals"]["calories"] <= remaining["calories"] + 0.1
        categories = [item["category"] for item in items]
        assert len(categories) == len(set(categories))
        assert "Chicken breast" not in names_in and "Protein bar" not in names_in
        assert abs(combo["totals"]["protein"] - sum(item["protein"] for item in items)) < 0.2
        assert combo["coverage"] == round(min(1.0, combo["totals"]["protein"] / 40), 3)
    scores = [combo["score"] for combo in combos]
    assert scores == sorted(scores, reverse=True)


def test_fast_food_is_only_suggested_when_allowed():
    remaining = {"calories": 450, "protein": 30, "carbs": 80, "fat": 30}
    default_names = [
        item["food_name"]
        for item in engine.rank_foods_for_remaining(COMBO_FOODS, remaining, "vegetarian", "protein", 10)
    ]
    assert "Protein bar" not in default_names
    allowed = [
        item["food_name"]
        for item in engine.rank_foods_for_remaining(
            COMBO_FOODS, remaining, "vegetarian", "protein", 10, avoid_categories=()
        )
    ]
    assert "Protein bar" in allowed


def test_a_food_that_adds_little_is_not_added_to_a_combination():
    remaining = {"calories": 700, "protein": 40, "carbs": 80, "fat": 30}
    singles = [
        item["food_name"]
        for item in engine.rank_foods_for_remaining(COMBO_FOODS, remaining, "vegan", "protein", 10)
    ]
    assert "Spinach" in singles
    combos = engine.suggest_combinations(COMBO_FOODS, remaining, "vegan", "protein", 3, 5)
    assert len(combos) >= 1
    for combo in combos:
        assert "Spinach" not in [item["food_name"] for item in combo["items"]]
        assert combo["coverage"] >= engine.MIN_COMBINATION_COVERAGE


def test_no_combinations_when_nothing_is_needed_or_fits():
    assert (
        engine.suggest_combinations(
            COMBO_FOODS, {"calories": 0, "protein": 30, "carbs": 5, "fat": 5}, "vegan"
        )
        == []
    )
    assert (
        engine.suggest_combinations(
            COMBO_FOODS, {"calories": 500, "protein": 0, "carbs": 5, "fat": 5}, "vegan"
        )
        == []
    )
    assert (
        engine.suggest_combinations(
            COMBO_FOODS, {"calories": 30, "protein": 30, "carbs": 5, "fat": 5}, "vegan"
        )
        == []
    )


def test_the_spec_example_vegetarian_with_500_kcal_and_30_g_protein_left():
    from modules.food_data import get_default_foods

    remaining = {"calories": 500, "protein": 30, "carbs": 60, "fat": 20}
    singles = engine.rank_foods_for_remaining(
        get_default_foods(), remaining, "vegetarian", "protein", 5
    )
    names_found = [item["food_name"] for item in singles]
    assert "Soya chunks (dry)" in names_found and "Paneer" in names_found
    for item in singles:
        assert item["calories"] <= 500 and item["category"] not in ("Snacks & Fast Food", "Oils & Fats")
        assert item["food_name"] not in ("Chicken breast (cooked)", "Egg (boiled)", "Salmon (cooked)")
    best = engine.suggest_combinations(get_default_foods(), remaining, "vegetarian", "protein")[0]
    assert best["coverage"] >= 0.85 and best["totals"]["calories"] <= 500


def test_neediest_macro_puts_protein_first():
    targets = {"protein": 100, "carbs": 250, "fat": 65}
    assert engine.neediest_macro({"protein": 60, "carbs": 50, "fat": 10}, targets) == "protein"
    assert engine.neediest_macro({"protein": 20, "carbs": 200, "fat": 60}, targets) == "protein"
    assert engine.neediest_macro({"protein": 30, "carbs": 60, "fat": 20}, targets) == "protein"
    assert engine.neediest_macro({"protein": 10, "carbs": 50, "fat": 40}, targets) == "fat"
    assert engine.neediest_macro({"protein": 5, "carbs": 200, "fat": 10}, targets) == "carbs"
    assert engine.neediest_macro({"protein": -20, "carbs": -5, "fat": 40}, targets) == "fat"


def test_oils_and_fats_are_not_suggested_by_default():
    foods = [
        food("Ghee", "Oils & Fats", 900, 0.0, 0.0, 100.0, "vegetarian", 10),
        food("Almonds", "Nuts", 579, 21.2, 21.6, 49.9, "vegan", 25),
    ]
    remaining = {"calories": 500, "protein": 30, "carbs": 60, "fat": 25}
    assert [
        item["food_name"]
        for item in engine.rank_foods_for_remaining(foods, remaining, "vegan", "fat", 5)
    ] == ["Almonds"]
