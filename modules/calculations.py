"""Nutrient scaling, input validation and goal calculations."""

import math

MAX_CALORIES_PER_100G = 900
MAX_QUANTITY_GRAMS = 5000

# Allowed range for each daily target: (lowest, highest). Used by the Settings page and the database.
TARGET_LIMITS = {
    "calorie_goal": (800, 6000),
    "protein_goal": (10, 400),
    "carbs_goal": (20, 800),
    "fat_goal": (10, 300),
}
TARGET_LABELS = {
    "calorie_goal": "Calorie target",
    "protein_goal": "Protein target",
    "carbs_goal": "Carbohydrate target",
    "fat_goal": "Fat target",
}


def to_number(value):
    """Try to turn a value into a float. Return None if that is not possible."""
    try:
        number = float(value)
    except (ValueError, TypeError):
        return None
    if not math.isfinite(number):
        return None
    return number


def calculate_nutrition(food, quantity):
    """
    Nutritional value consumed = (quantity in grams / 100) x value per 100 g.
    Returns a tuple: (calories, protein, carbs, fat)
    """
    factor = quantity / 100
    calories = round(food["calories"] * factor, 1)
    protein = round(food["protein"] * factor, 1)
    carbs = round(food["carbs"] * factor, 1)
    fat = round(food["fat"] * factor, 1)
    return (calories, protein, carbs, fat)


def validate_quantity(value):
    """Check a quantity in grams. Returns (quantity, error_message)."""
    quantity = to_number(value)
    if quantity is None:
        return None, "Quantity must be a number."
    if quantity <= 0:
        return None, "Quantity must be greater than 0 grams."
    if quantity > MAX_QUANTITY_GRAMS:
        return None, "Quantity cannot be more than " + str(MAX_QUANTITY_GRAMS) + " grams."
    return quantity, ""


def resolve_category(typed_category, existing_categories):
    """
    If the typed category matches an existing one (ignoring upper/lower case),
    use the existing spelling. Otherwise use what the user typed.
    """
    typed_category = typed_category.strip()
    for category in existing_categories:
        if category.lower() == typed_category.lower():
            return category
    return typed_category


def validate_extra_food_fields(extras):
    """
    Check the optional food fields: fibre, sugar, sodium, diet type and typical serving.
    Returns a tuple: (clean_dictionary, list_of_errors). Empty fibre/sugar/sodium become None (unknown).
    """
    errors = []
    clean = {
        "fibre": None,
        "sugar": None,
        "sodium": None,
        "diet_type": "non_vegetarian",
        "serving_g": None,
    }
    limits = {"fibre": ("Fibre", 100), "sugar": ("Sugar", 100), "sodium": ("Sodium", 40000)}
    for key in limits:
        label, highest = limits[key]
        raw = extras.get(key)
        if raw is None or raw == "":
            continue
        number = to_number(raw)
        if number is None:
            errors.append(label + " must be a number.")
        elif number < 0 or number > highest:
            errors.append(label + " must be between 0 and " + str(highest) + ".")
        else:
            clean[key] = round(number, 1)

    serving = extras.get("serving_g")
    if serving is not None and serving != "":
        number = to_number(serving)
        if number is None or number <= 0 or number > 2000:
            errors.append("Typical serving must be between 1 and 2000 grams.")
        else:
            clean["serving_g"] = round(number, 1)

    diet_type = extras.get("diet_type", "non_vegetarian")
    if diet_type not in ("vegan", "vegetarian", "eggetarian", "non_vegetarian"):
        errors.append("Please choose a diet type for this food.")
    else:
        clean["diet_type"] = diet_type
    return clean, errors


def validate_food_inputs(
    name, category, calories, protein, carbs, fat, existing_names, original_name="", extras=None
):
    """
    Validate the values entered for a food item.
    Returns a tuple: (food_dictionary, list_of_error_messages).
    If there are errors, the food dictionary is None.
    """
    errors = []
    name = str(name).strip()
    category = str(category).strip()

    if name == "":
        errors.append("Food name cannot be empty.")
    elif len(name) > 60:
        errors.append("Food name must be 60 characters or fewer.")
    else:
        allowed_symbols = "()-/'&., "
        for character in name:
            if not (character.isalnum() or character in allowed_symbols):
                errors.append("Food name contains an unsupported symbol: " + character)
                break

        for existing in existing_names:
            same_as_original = existing.lower() == original_name.lower()
            if existing.lower() == name.lower() and not same_as_original:
                errors.append("A food named '" + existing + "' already exists.")
                break

    if category == "":
        errors.append("Please choose or type a category.")

    values = {}
    labels = {"calories": "Calories", "protein": "Protein", "carbs": "Carbohydrates", "fat": "Fat"}
    raw_values = {"calories": calories, "protein": protein, "carbs": carbs, "fat": fat}
    for key in raw_values:
        number = to_number(raw_values[key])
        if number is None:
            errors.append(labels[key] + " must be a number.")
        elif number < 0:
            errors.append(labels[key] + " cannot be negative.")
        else:
            values[key] = number

    if len(values) == 4:
        if values["calories"] > MAX_CALORIES_PER_100G:
            errors.append("Calories per 100 g cannot be more than " + str(MAX_CALORIES_PER_100G) + ".")
        for key in ("protein", "carbs", "fat"):
            if values[key] > 100:
                errors.append(labels[key] + " per 100 g cannot be more than 100 g.")
        if values["protein"] + values["carbs"] + values["fat"] > 100:
            errors.append(
                "Protein + carbohydrates + fat cannot add up to more than 100 g per 100 g of food."
            )

    extra_values = {
        "fibre": None,
        "sugar": None,
        "sodium": None,
        "diet_type": "non_vegetarian",
        "serving_g": None,
    }
    if extras is not None:
        extra_values, extra_errors = validate_extra_food_fields(extras)
        errors = errors + extra_errors

    if len(errors) > 0:
        return None, errors

    food = {
        "food_name": name,
        "category": category,
        "calories": round(values["calories"], 1),
        "protein": round(values["protein"], 1),
        "carbs": round(values["carbs"], 1),
        "fat": round(values["fat"], 1),
    }
    food.update(extra_values)
    return food, errors


def check_calorie_consistency(food):
    """
    Protein and carbs give about 4 kcal per gram, fat gives about 9 kcal per gram.
    If the calories typed in are very different from that estimate,
    return a friendly warning. Otherwise return an empty string.
    """
    expected = food["protein"] * 4 + food["carbs"] * 4 + food["fat"] * 9
    difference = abs(food["calories"] - expected)
    biggest = max(food["calories"], expected)
    if difference > 25 and difference > 0.25 * biggest:
        return (
            "Heads up: protein, carbs and fat suggest about "
            + str(round(expected))
            + " kcal per 100 g, but you entered "
            + str(round(food["calories"]))
            + " kcal. Please double-check the values."
        )
    return ""


def get_food_names(foods):
    """Return the food names as a sorted list."""
    names = []
    for food in foods:
        names.append(food["food_name"])
    return sorted(names, key=str.lower)


def get_categories(foods):
    """Return the unique food categories (a SET removes duplicates), sorted."""
    categories = set()
    for food in foods:
        categories.add(food["category"])
    return sorted(categories, key=str.lower)


def find_food(foods, name):
    """Find a food dictionary by its name. Returns None if it is not found."""
    for food in foods:
        if food["food_name"] == name:
            return food
    return None


def search_foods(foods, search_text, category):
    """Return the foods whose name contains the search text and match the category."""
    search_text = search_text.strip().lower()
    results = []
    for food in foods:
        name_matches = (search_text == "") or (search_text in food["food_name"].lower())
        category_matches = (category == "All categories") or (food["category"] == category)
        if name_matches and category_matches:
            results.append(food)
    return results


def validate_display_name(display_name):
    """Check a display name. Returns a list of error messages (empty if it is fine)."""
    errors = []
    display_name = str(display_name).strip()
    if len(display_name) > 30:
        errors.append("Your name must be 30 characters or fewer.")
    for character in display_name:
        if not (character.isalnum() or character in " .'-"):
            errors.append("Your name can only contain letters, numbers, spaces and . ' -")
            break
    return errors


def validate_settings(display_name, calorie_goal, protein_goal, carbs_goal, fat_goal):
    """
    Check the values typed in the Settings page.
    Returns a tuple: (settings_dictionary, list_of_error_messages).
    """
    errors = validate_display_name(display_name)
    entered = {
        "calorie_goal": calorie_goal,
        "protein_goal": protein_goal,
        "carbs_goal": carbs_goal,
        "fat_goal": fat_goal,
    }
    for key in TARGET_LIMITS:
        low, high = TARGET_LIMITS[key]
        number = to_number(entered[key])
        if number is None:
            errors.append(TARGET_LABELS[key] + " must be a number.")
        elif number < low or number > high:
            errors.append(
                TARGET_LABELS[key] + " must be between " + str(low) + " and " + str(high) + "."
            )

    if len(errors) > 0:
        return None, errors
    settings = {
        "display_name": str(display_name).strip(),
        "calorie_goal": int(calorie_goal),
        "protein_goal": int(protein_goal),
        "carbs_goal": int(carbs_goal),
        "fat_goal": int(fat_goal),
    }
    return settings, errors


def make_daily_summary(total_calories, protein, carbs, fat, goal, entry_count):
    """Write a short plain-English summary of one day."""
    if entry_count == 0:
        return "Nothing has been logged for this day yet."

    percent = percentage(total_calories, goal)
    if percent < 50:
        status = "You still have plenty of room in today's calorie goal."
    elif percent < 90:
        status = "You are making good progress towards your calorie goal."
    elif percent <= 100:
        status = "You are very close to your calorie goal."
    else:
        status = "You have gone over your calorie goal."

    if entry_count == 1:
        items = "1 food item"
    else:
        items = str(entry_count) + " food items"

    summary = (
        items
        + " logged, totalling "
        + str(round(total_calories))
        + " kcal ("
        + str(round(percent))
        + "% of your "
        + str(round(goal))
        + " kcal goal). "
        + status
        + " Protein "
        + str(round(protein))
        + " g, carbohydrates "
        + str(round(carbs))
        + " g, fat "
        + str(round(fat))
        + " g."
    )
    return summary


def percentage(value, target):
    """How many percent of the target has been reached (0 if there is no target)."""
    if target <= 0:
        return 0.0
    return value / target * 100


def suggest_macro_targets(calorie_goal):
    """
    A balanced split: 20% of calories from protein, 50% from carbohydrates, 30% from fat.
    Protein and carbs give 4 kcal per gram, fat gives 9 kcal per gram.
    Returns a tuple: (protein_grams, carbs_grams, fat_grams)
    """
    protein = round(calorie_goal * 0.20 / 4)
    carbs = round(calorie_goal * 0.50 / 4)
    fat = round(calorie_goal * 0.30 / 9)
    return (protein, carbs, fat)


def get_greeting(hour):
    """Choose a greeting for the hour of the day (0-23)."""
    if hour < 12:
        return "Good morning"
    elif hour < 17:
        return "Good afternoon"
    else:
        return "Good evening"


def get_initials(name):
    """'Asha Rao' -> 'AR'. Returns an empty string if there is no name."""
    initials = ""
    for word in name.split()[:2]:
        initials = initials + word[0].upper()
    return initials
