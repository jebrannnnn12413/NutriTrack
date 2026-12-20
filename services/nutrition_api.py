"""FoodData Central requests and nutrient normalization."""

import math
import re

import requests

from modules import calculations

ENDPOINT = "https://api.nal.usda.gov/fdc/v1/foods/search"
# FDC nutrient IDs in order of preference. Energy in kJ uses a separate ID.
FIELDS = {
    "calories": ((1008, 2048, 2047), "kcal"),
    "protein": ((1003,), "g"),
    "carbs": ((1005,), "g"),
    "fat": ((1004,), "g"),
    "fibre": ((1079,), "g"),
    "sugar": ((2000, 1063), "g"),
    "sodium": ((1093,), "mg"),
}


class SearchError(Exception):
    """Displayable message, never include request URLs or credentials."""


def normalize_food(record):
    """Return a per-100 g record or None when required values are unreliable."""
    if not isinstance(record, dict) or not str(record.get("fdcId", "")).isdigit():
        return None
    title = record.get("description")
    rows = record.get("foodNutrients")
    if not isinstance(title, str) or not title.strip() or not isinstance(rows, list):
        return None
    values = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        try:
            value = float(row["value"])
            nutrient = int(row["nutrientId"])
        except (KeyError, ValueError, TypeError, OverflowError):
            continue
        if math.isfinite(value) and value >= 0:
            values[nutrient, str(row.get("unitName", "")).strip().lower()] = value
    food = {}
    for key, (ids, unit) in FIELDS.items():
        food[key] = next((values[i, unit] for i in ids if (i, unit) in values), None)
    if any(food[key] is None for key in ("calories", "protein", "carbs", "fat")):
        return None
    if food["calories"] > 900 or any(food[k] > 100 for k in ("protein", "carbs", "fat")):
        return None
    name = "".join(ch if ch.isalnum() or ch in "()-/'&., " else " " for ch in title)
    food.update(
        food_name=re.sub(r"\s+", " ", name).strip()[:60],
        description=title.strip(),
        brand=str(record.get("brandOwner") or record.get("dataType") or ""),
        source="usda",
        external_id=str(record["fdcId"]),
    )
    return food


def search_foods(query, api_key):
    query = query.strip()
    if not 2 <= len(query) <= 100:
        raise SearchError("Enter a food name between 2 and 100 characters.")
    if not api_key.strip():
        raise SearchError("Set USDA_API_KEY to enable online search. You can still add foods manually.")
    try:
        response = requests.get(
            ENDPOINT,
            params={"query": query, "pageSize": 25},
            headers={"X-Api-Key": api_key.strip()},
            timeout=(4, 12),
            allow_redirects=False,
        )
    except requests.RequestException:
        raise SearchError("Could not reach USDA. Check your connection and try again.") from None
    if response.status_code in (401, 403):
        raise SearchError("USDA did not accept this key. Check USDA_API_KEY.")
    if response.status_code == 429:
        raise SearchError("USDA search limit reached. Try again later.")
    if response.status_code != 200:
        raise SearchError("USDA search is unavailable. Try again later.")
    try:
        rows = response.json()["foods"]
        if not isinstance(rows, list):
            raise ValueError
    except (ValueError, KeyError, TypeError):
        raise SearchError("USDA returned an unexpected response. Try again later.") from None
    foods = [food for row in rows if (food := normalize_food(row)) is not None]
    if rows and not foods:
        raise SearchError(
            "No results had complete calorie and macro data. Try a more specific food name."
        )
    return foods


def prepare_import(record, name, category, diet, existing):
    if any(
        f.get("source") == "usda" and f.get("external_id") == record["external_id"] for f in existing
    ):
        return None, ["This USDA item is already in your food database."]
    extras = {key: record[key] for key in ("fibre", "sugar", "sodium")}
    extras["diet_type"] = diet
    food, errors = calculations.validate_food_inputs(
        name,
        category,
        record["calories"],
        record["protein"],
        record["carbs"],
        record["fat"],
        calculations.get_food_names(existing),
        extras=extras,
    )
    if food:
        food.update(source="usda", external_id=record["external_id"])
    return food, errors
