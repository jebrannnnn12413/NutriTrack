from modules import calculations as calc
from modules import food_data

FOOD = {"food_name": "Test", "category": "Test", "calories": 200, "protein": 10, "carbs": 20, "fat": 5}


def test_nutrition_formula_quantity_divided_by_100_times_value():
    assert calc.calculate_nutrition(FOOD, 150) == (300.0, 15.0, 30.0, 7.5)
    assert calc.calculate_nutrition(FOOD, 100) == (200.0, 10.0, 20.0, 5.0)
    assert calc.calculate_nutrition(FOOD, 50) == (100.0, 5.0, 10.0, 2.5)


def test_validate_quantity():
    assert calc.validate_quantity("150") == (150.0, "")
    for bad in ("abc", -5, 0, 99999, None, float("nan")):
        quantity, error = calc.validate_quantity(bad)
        assert quantity is None and error != ""


def test_validate_food_accepts_good_input_and_extras():
    food, errors = calc.validate_food_inputs(
        "Tofu",
        "Pulses",
        144,
        15.8,
        2.8,
        8.7,
        [],
        extras={"fibre": "2.3", "diet_type": "vegan", "serving_g": 100},
    )
    assert (
        errors == [] and food["fibre"] == 2.3 and food["diet_type"] == "vegan" and food["sugar"] is None
    )


def test_validate_food_rejects_bad_input():
    assert calc.validate_food_inputs("", "X", 100, 1, 1, 1, [])[0] is None
    assert calc.validate_food_inputs("Bad#name", "X", 100, 1, 1, 1, [])[0] is None
    assert calc.validate_food_inputs("A", "", 100, 1, 1, 1, [])[0] is None
    assert calc.validate_food_inputs("A", "X", 1000, 1, 1, 1, [])[0] is None
    assert calc.validate_food_inputs("A", "X", 100, 60, 60, 1, [])[0] is None
    assert calc.validate_food_inputs("A", "X", -1, 1, 1, 1, [])[0] is None
    food, errors = calc.validate_food_inputs(
        "A", "X", 100, 1, 1, 1, [], extras={"fibre": -2, "diet_type": "x"}
    )
    assert food is None and len(errors) == 2


def test_duplicate_names_ignore_case_but_editing_own_name_is_allowed():
    assert calc.validate_food_inputs("paneer", "Dairy", 100, 1, 1, 1, ["Paneer"])[0] is None
    assert (
        calc.validate_food_inputs("paneer", "Dairy", 100, 1, 1, 1, ["Paneer"], original_name="Paneer")[
            0
        ]
        is not None
    )


def test_search_and_categories_use_unique_values():
    foods = [
        dict(FOOD, food_name="White rice", category="Grains"),
        dict(FOOD, food_name="Brown rice", category="Grains"),
        dict(FOOD, food_name="Apple", category="Fruits"),
    ]
    assert calc.get_categories(foods) == ["Fruits", "Grains"]
    assert len(calc.search_foods(foods, "RICE", "All categories")) == 2
    assert len(calc.search_foods(foods, "", "Fruits")) == 1
    assert calc.search_foods(foods, "zzz", "All categories") == []


def test_percentage_and_greeting_and_summary():
    assert calc.percentage(50, 200) == 25.0 and calc.percentage(5, 0) == 0.0
    assert (
        calc.get_greeting(8) == "Good morning"
        and calc.get_greeting(14) == "Good afternoon"
        and calc.get_greeting(20) == "Good evening"
    )
    assert "Nothing" in calc.make_daily_summary(0, 0, 0, 0, 2000, 0)
    assert "over your calorie goal" in calc.make_daily_summary(2500, 100, 200, 50, 2000, 3)


def test_calorie_consistency_warning():
    assert calc.check_calorie_consistency(dict(FOOD, calories=200, protein=10, carbs=20, fat=8)) == ""
    assert "double-check" in calc.check_calorie_consistency(
        dict(FOOD, calories=800, protein=1, carbs=1, fat=1)
    )


def test_settings_validation_uses_target_limits():
    settings, errors = calc.validate_settings("Jebran", 2000, 100, 250, 65)
    assert errors == [] and settings["calorie_goal"] == 2000
    assert len(calc.validate_settings("Jebran", 100, 100, 250, 65)[1]) == 1
    assert len(calc.validate_settings("B<d", 2000, 100, 250, 65)[1]) == 1


def test_built_in_foods_are_complete_and_consistent():
    foods = food_data.get_default_foods()
    assert len(foods) == 39
    for food in foods:
        clean, errors = calc.validate_food_inputs(
            food["food_name"],
            food["category"],
            food["calories"],
            food["protein"],
            food["carbs"],
            food["fat"],
            [],
            extras=food,
        )
        assert errors == [], (food["food_name"], errors)
        assert calc.check_calorie_consistency(food) == "", food["food_name"]


def test_diet_rules():
    assert food_data.diet_allows("vegetarian", "vegan") and food_data.diet_allows(
        "vegetarian", "vegetarian"
    )
    assert not food_data.diet_allows("vegetarian", "eggetarian")
    assert not food_data.diet_allows("vegan", "vegetarian")
    assert food_data.diet_allows("non_vegetarian", "vegan")
    assert not food_data.diet_allows("vegetarian", "unknown")
