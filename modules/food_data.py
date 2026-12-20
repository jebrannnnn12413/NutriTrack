"""Starter foods with approximate nutrient values per 100 g."""

FOOD_COLUMNS = ["food_name", "category", "calories", "protein", "carbs", "fat"]

FOOD_DISCLAIMER = (
    "All nutrition values are approximate estimates per 100 g. "
    "They change with brand, recipe and cooking method, "
    "so please do not treat them as medical advice."
)

# food name -> information (calories in kcal, protein/carbs/fat in grams per 100 g)
FOOD_DATABASE = {
    "Roti (cooked)": {
        "category": "Grains & Breads",
        "calories": 297,
        "protein": 9.6,
        "carbs": 46.0,
        "fat": 7.5,
    },
    "White rice (cooked)": {
        "category": "Grains & Breads",
        "calories": 130,
        "protein": 2.7,
        "carbs": 28.0,
        "fat": 0.3,
    },
    "White rice (raw)": {
        "category": "Grains & Breads",
        "calories": 365,
        "protein": 7.1,
        "carbs": 80.0,
        "fat": 0.7,
    },
    "Brown rice (cooked)": {
        "category": "Grains & Breads",
        "calories": 112,
        "protein": 2.3,
        "carbs": 23.5,
        "fat": 0.8,
    },
    "Rolled oats (raw)": {
        "category": "Grains & Breads",
        "calories": 389,
        "protein": 16.9,
        "carbs": 66.3,
        "fat": 6.9,
    },
    "White bread": {
        "category": "Grains & Breads",
        "calories": 265,
        "protein": 9.0,
        "carbs": 49.0,
        "fat": 3.2,
    },
    "Whole wheat bread": {
        "category": "Grains & Breads",
        "calories": 247,
        "protein": 13.0,
        "carbs": 41.0,
        "fat": 3.4,
    },
    "Dosa (plain)": {
        "category": "Grains & Breads",
        "calories": 168,
        "protein": 3.9,
        "carbs": 29.0,
        "fat": 3.7,
    },
    "Idli (steamed)": {
        "category": "Grains & Breads",
        "calories": 130,
        "protein": 3.9,
        "carbs": 26.0,
        "fat": 0.4,
    },
    "Poha (cooked)": {
        "category": "Grains & Breads",
        "calories": 130,
        "protein": 2.6,
        "carbs": 24.0,
        "fat": 2.5,
    },
    "Pasta (cooked)": {
        "category": "Grains & Breads",
        "calories": 158,
        "protein": 5.8,
        "carbs": 30.9,
        "fat": 0.9,
    },
    "Dal (cooked)": {
        "category": "Pulses & Legumes",
        "calories": 118,
        "protein": 6.5,
        "carbs": 16.0,
        "fat": 3.0,
    },
    "Rajma (boiled)": {
        "category": "Pulses & Legumes",
        "calories": 127,
        "protein": 8.7,
        "carbs": 22.8,
        "fat": 0.5,
    },
    "Chole (boiled)": {
        "category": "Pulses & Legumes",
        "calories": 164,
        "protein": 8.9,
        "carbs": 27.4,
        "fat": 2.6,
    },
    "Soya chunks (dry)": {
        "category": "Pulses & Legumes",
        "calories": 345,
        "protein": 52.0,
        "carbs": 33.0,
        "fat": 0.5,
    },
    "Milk (whole)": {
        "category": "Dairy & Eggs",
        "calories": 62,
        "protein": 3.2,
        "carbs": 4.8,
        "fat": 3.3,
    },
    "Curd (whole milk)": {
        "category": "Dairy & Eggs",
        "calories": 61,
        "protein": 3.5,
        "carbs": 4.7,
        "fat": 3.3,
    },
    "Paneer": {"category": "Dairy & Eggs", "calories": 296, "protein": 18.3, "carbs": 3.4, "fat": 22.8},
    "Egg (boiled)": {
        "category": "Dairy & Eggs",
        "calories": 155,
        "protein": 12.6,
        "carbs": 1.1,
        "fat": 10.6,
    },
    "Cheddar cheese": {
        "category": "Dairy & Eggs",
        "calories": 403,
        "protein": 25.0,
        "carbs": 1.3,
        "fat": 33.0,
    },
    "Chicken breast (cooked)": {
        "category": "Meat & Fish",
        "calories": 165,
        "protein": 31.0,
        "carbs": 0.0,
        "fat": 3.6,
    },
    "Chicken breast (raw)": {
        "category": "Meat & Fish",
        "calories": 120,
        "protein": 22.5,
        "carbs": 0.0,
        "fat": 2.6,
    },
    "Rohu fish (raw)": {
        "category": "Meat & Fish",
        "calories": 97,
        "protein": 16.6,
        "carbs": 0.0,
        "fat": 1.4,
    },
    "Salmon (cooked)": {
        "category": "Meat & Fish",
        "calories": 206,
        "protein": 22.0,
        "carbs": 0.0,
        "fat": 12.0,
    },
    "Banana": {"category": "Fruits", "calories": 89, "protein": 1.1, "carbs": 22.8, "fat": 0.3},
    "Apple": {"category": "Fruits", "calories": 52, "protein": 0.3, "carbs": 13.8, "fat": 0.2},
    "Mango": {"category": "Fruits", "calories": 60, "protein": 0.8, "carbs": 15.0, "fat": 0.4},
    "Orange": {"category": "Fruits", "calories": 47, "protein": 0.9, "carbs": 11.8, "fat": 0.1},
    "Potato (boiled)": {
        "category": "Vegetables",
        "calories": 87,
        "protein": 1.9,
        "carbs": 20.1,
        "fat": 0.1,
    },
    "Spinach (raw)": {
        "category": "Vegetables",
        "calories": 23,
        "protein": 2.9,
        "carbs": 3.6,
        "fat": 0.4,
    },
    "Tomato (raw)": {
        "category": "Vegetables",
        "calories": 18,
        "protein": 0.9,
        "carbs": 3.9,
        "fat": 0.2,
    },
    "Broccoli (raw)": {
        "category": "Vegetables",
        "calories": 34,
        "protein": 2.8,
        "carbs": 6.6,
        "fat": 0.4,
    },
    "Almonds": {
        "category": "Nuts & Seeds",
        "calories": 579,
        "protein": 21.2,
        "carbs": 21.6,
        "fat": 49.9,
    },
    "Peanut butter": {
        "category": "Nuts & Seeds",
        "calories": 588,
        "protein": 25.0,
        "carbs": 20.0,
        "fat": 50.0,
    },
    "Walnuts": {
        "category": "Nuts & Seeds",
        "calories": 654,
        "protein": 15.2,
        "carbs": 13.7,
        "fat": 65.2,
    },
    "Ghee": {"category": "Oils & Fats", "calories": 900, "protein": 0.0, "carbs": 0.0, "fat": 100.0},
    "Samosa": {
        "category": "Snacks & Fast Food",
        "calories": 262,
        "protein": 3.5,
        "carbs": 24.0,
        "fat": 17.0,
    },
    "Pizza (cheese)": {
        "category": "Snacks & Fast Food",
        "calories": 266,
        "protein": 11.0,
        "carbs": 33.0,
        "fat": 10.0,
    },
    "French fries": {
        "category": "Snacks & Fast Food",
        "calories": 312,
        "protein": 3.4,
        "carbs": 41.0,
        "fat": 15.0,
    },
}


# Extra information for every built-in food: (fibre per 100 g, diet type, typical serving in grams).
# Fibre values are approximate estimates like all other values.
# Diet types, from strictest to most open: vegan < vegetarian < eggetarian < non_vegetarian
FOOD_EXTRAS = {
    "Roti (cooked)": (3.7, "vegetarian", 40),
    "White rice (cooked)": (0.4, "vegan", 150),
    "White rice (raw)": (1.3, "vegan", 50),
    "Brown rice (cooked)": (1.8, "vegan", 150),
    "Rolled oats (raw)": (10.6, "vegan", 40),
    "White bread": (2.7, "vegan", 30),
    "Whole wheat bread": (6.0, "vegan", 30),
    "Dosa (plain)": (1.0, "vegan", 100),
    "Idli (steamed)": (1.0, "vegan", 40),
    "Poha (cooked)": (1.0, "vegan", 150),
    "Pasta (cooked)": (1.8, "vegan", 150),
    "Dal (cooked)": (3.0, "vegetarian", 150),
    "Rajma (boiled)": (6.4, "vegan", 150),
    "Chole (boiled)": (7.6, "vegan", 150),
    "Soya chunks (dry)": (13.0, "vegan", 30),
    "Milk (whole)": (0.0, "vegetarian", 200),
    "Curd (whole milk)": (0.0, "vegetarian", 150),
    "Paneer": (0.0, "vegetarian", 100),
    "Egg (boiled)": (0.0, "eggetarian", 50),
    "Cheddar cheese": (0.0, "vegetarian", 30),
    "Chicken breast (cooked)": (0.0, "non_vegetarian", 120),
    "Chicken breast (raw)": (0.0, "non_vegetarian", 120),
    "Rohu fish (raw)": (0.0, "non_vegetarian", 120),
    "Salmon (cooked)": (0.0, "non_vegetarian", 120),
    "Banana": (2.6, "vegan", 120),
    "Apple": (2.4, "vegan", 150),
    "Mango": (1.6, "vegan", 150),
    "Orange": (2.4, "vegan", 130),
    "Potato (boiled)": (1.8, "vegan", 150),
    "Spinach (raw)": (2.2, "vegan", 80),
    "Tomato (raw)": (1.2, "vegan", 100),
    "Broccoli (raw)": (2.6, "vegan", 100),
    "Almonds": (12.5, "vegan", 25),
    "Peanut butter": (6.0, "vegan", 20),
    "Walnuts": (6.7, "vegan", 25),
    "Ghee": (0.0, "vegetarian", 10),
    "Samosa": (3.0, "vegetarian", 60),
    "Pizza (cheese)": (2.3, "vegetarian", 100),
    "French fries": (3.8, "vegan", 100),
}

DIET_TYPES = ["vegan", "vegetarian", "eggetarian", "non_vegetarian"]
DIET_LEVELS = {"vegan": 0, "vegetarian": 1, "eggetarian": 2, "non_vegetarian": 3}
DIET_LABELS = {
    "vegan": "Vegan",
    "vegetarian": "Vegetarian",
    "eggetarian": "Eggetarian",
    "non_vegetarian": "Non-vegetarian",
}


def diet_allows(preference, food_diet_type):
    """
    Can someone with this dietary preference eat this food?
    A vegetarian can eat vegan and vegetarian foods, an eggetarian can also eat eggs, and so on.
    """
    if preference not in DIET_LEVELS or food_diet_type not in DIET_LEVELS:
        return False
    return DIET_LEVELS[food_diet_type] <= DIET_LEVELS[preference]


# They are only used by the optional "demo data" button so that the charts
# have something to show during a presentation.
SAMPLE_MENUS = [
    [
        ("Rolled oats (raw)", 50),
        ("Milk (whole)", 250),
        ("Banana", 120),
        ("Roti (cooked)", 120),
        ("Dal (cooked)", 200),
        ("White rice (cooked)", 180),
        ("Paneer", 80),
        ("Apple", 150),
    ],
    [
        ("Idli (steamed)", 200),
        ("Egg (boiled)", 100),
        ("Roti (cooked)", 100),
        ("Rajma (boiled)", 200),
        ("White rice (cooked)", 150),
        ("Curd (whole milk)", 150),
        ("Almonds", 20),
    ],
    [
        ("Dosa (plain)", 150),
        ("Peanut butter", 20),
        ("Whole wheat bread", 60),
        ("Chicken breast (cooked)", 150),
        ("White rice (cooked)", 200),
        ("Chole (boiled)", 150),
        ("Orange", 130),
        ("Samosa", 60),
    ],
]


def get_default_foods():
    """Convert the FOOD_DATABASE dictionary into a list of food dictionaries."""
    foods = []
    for name in FOOD_DATABASE:
        info = FOOD_DATABASE[name]
        fibre, diet_type, serving = FOOD_EXTRAS[name]
        food = {
            "food_name": name,
            "category": info["category"],
            "calories": float(info["calories"]),
            "protein": float(info["protein"]),
            "carbs": float(info["carbs"]),
            "fat": float(info["fat"]),
            "fibre": float(fibre),
            "sugar": None,
            "sodium": None,
            "diet_type": diet_type,
            "serving_g": float(serving),
            "source": "seed",
            "external_id": "",
        }
        foods.append(food)
    return foods
