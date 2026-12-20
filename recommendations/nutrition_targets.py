"""Profile validation and daily energy estimates."""

from modules.calculations import to_number

ACTIVITY_LEVELS = {
    "sedentary": ("Sedentary (little or no exercise)", 1.2),
    "light": ("Lightly active (exercise 1-3 days a week)", 1.375),
    "moderate": ("Moderately active (exercise 3-5 days a week)", 1.55),
    "active": ("Very active (exercise 6-7 days a week)", 1.725),
    "very_active": ("Extra active (hard training or a physical job)", 1.9),
}

# goal -> (label, calorie change compared with maintenance, grams of protein per kg of body weight)
GOALS = {
    "lose": ("Lose weight", -0.15, 1.6),
    "maintain": ("Maintain weight", 0.0, 1.2),
    "gain": ("Gain muscle / weight", 0.10, 1.8),
}

SEX_OPTIONS = {"male": "Male", "female": "Female", "other": "Prefer not to say / other"}
MIN_CALORIES = 1200
FAT_SHARE = 0.28
MAX_PROTEIN_SHARE = 0.35


def calculate_bmr(sex, weight_kg, height_cm, age):
    """
    Basal metabolic rate = calories the body burns at rest (Mifflin-St Jeor equation):
    10 x weight(kg) + 6.25 x height(cm) - 5 x age + constant   (constant: +5 male, -161 female)
    """
    constants = {"male": 5, "female": -161, "other": -78}
    return 10 * weight_kg + 6.25 * height_cm - 5 * age + constants[sex]


def calculate_tdee(bmr, activity_level):
    """Total daily energy expenditure = BMR x activity factor."""
    return bmr * ACTIVITY_LEVELS[activity_level][1]


def validate_profile(age, sex, height_cm, weight_kg, activity_level, goal, diet_type):
    """Returns a tuple: (clean_profile_dictionary or None, list_of_error_messages)."""
    errors = []
    clean = {}

    number = to_number(age)
    if number is None or number != int(number) or number < 13 or number > 100:
        errors.append("Age must be a whole number between 13 and 100.")
    else:
        clean["age"] = int(number)

    number = to_number(height_cm)
    if number is None or number < 100 or number > 250:
        errors.append("Height must be between 100 and 250 cm.")
    else:
        clean["height_cm"] = round(number, 1)

    number = to_number(weight_kg)
    if number is None or number < 25 or number > 300:
        errors.append("Weight must be between 25 and 300 kg.")
    else:
        clean["weight_kg"] = round(number, 1)

    if sex not in SEX_OPTIONS:
        errors.append("Please choose an option for sex.")
    else:
        clean["sex"] = sex
    if activity_level not in ACTIVITY_LEVELS:
        errors.append("Please choose an activity level.")
    else:
        clean["activity_level"] = activity_level
    if goal not in GOALS:
        errors.append("Please choose a goal.")
    else:
        clean["goal"] = goal
    if diet_type not in ("vegan", "vegetarian", "eggetarian", "non_vegetarian"):
        errors.append("Please choose a dietary preference.")
    else:
        clean["diet_type"] = diet_type

    if len(errors) > 0:
        return None, errors
    return clean, errors


def suggest_targets(age, sex, height_cm, weight_kg, activity_level, goal):
    """
    Suggest daily targets. Returns a tuple: (result_dictionary or None, list_of_error_messages).
    The result has: bmr, tdee, calorie_target, protein_target, carbs_target, fat_target, notes.
    """
    clean, errors = validate_profile(age, sex, height_cm, weight_kg, activity_level, goal, "vegetarian")
    if clean is None:
        return None, errors

    bmr = calculate_bmr(clean["sex"], clean["weight_kg"], clean["height_cm"], clean["age"])
    tdee = calculate_tdee(bmr, clean["activity_level"])
    label, calorie_change, protein_per_kg = GOALS[clean["goal"]]

    notes = []
    calories = tdee * (1 + calorie_change)
    if calories < MIN_CALORIES:
        calories = MIN_CALORIES
        notes.append(
            "The suggested calories were raised to "
            + str(MIN_CALORIES)
            + " kcal, a commonly used lower limit."
        )
    calories = round(calories / 50) * 50

    protein_grams = clean["weight_kg"] * protein_per_kg
    if protein_grams * 4 > calories * MAX_PROTEIN_SHARE:
        protein_grams = calories * MAX_PROTEIN_SHARE / 4
        notes.append("Protein was limited to 35% of your calories.")
    fat_grams = calories * FAT_SHARE / 9
    carbs_grams = (calories - protein_grams * 4 - fat_grams * 9) / 4

    result = {
        "bmr": round(bmr),
        "tdee": round(tdee),
        "calorie_target": int(calories),
        "protein_target": int(round(protein_grams)),
        "carbs_target": int(round(carbs_grams)),
        "fat_target": int(round(fat_grams)),
        "notes": notes,
    }
    return result, []
