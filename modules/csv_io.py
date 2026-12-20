"""CSV import, normalization and spreadsheet-safe export."""

import csv
import io
import os
from datetime import datetime

from database import models
from modules import calculations

FOOD_COLUMNS = [
    "food_name",
    "category",
    "calories",
    "protein",
    "carbs",
    "fat",
    "fibre",
    "sugar",
    "sodium",
    "diet_type",
    "serving_g",
]
LOG_COLUMNS = [
    "date",
    "time",
    "food_name",
    "category",
    "quantity",
    "calories",
    "protein",
    "carbs",
    "fat",
    "fibre",
    "source",
]
MAX_ROWS = 20000


def _to_csv_text(columns, rows):
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        clean_row = {}
        for column in columns:
            value = row.get(column)
            clean_row[column] = "" if value is None else value  # unknown values become empty cells
        writer.writerow(clean_row)
    return buffer.getvalue()


def export_foods_csv(user_id):
    return _to_csv_text(FOOD_COLUMNS, models.load_foods(user_id))


def export_log_csv(user_id):
    return _to_csv_text(LOG_COLUMNS, models.load_log(user_id))


def parse_csv_text(text):
    """Turn CSV text into a list of dictionaries. Returns (rows, error_message)."""
    text = text.lstrip("\ufeff")
    try:
        reader = csv.DictReader(io.StringIO(text))
        rows = []
        for row in reader:
            rows.append(row)
            if len(rows) > MAX_ROWS:
                return [], "The file has more than " + str(MAX_ROWS) + " rows."
    except csv.Error as error:
        return [], "The file is not a valid CSV file: " + str(error)
    if reader.fieldnames is None:
        return [], "The file is empty."
    return rows, ""


def _text(row, key):
    value = row.get(key)
    return "" if value is None else str(value).strip()


def _optional_number(row, key):
    """An empty cell means 'unknown' (None). Returns (value, ok)."""
    text = _text(row, key)
    if text == "":
        return None, True
    number = calculations.to_number(text)
    if number is None:
        return None, False
    return number, True


def valid_time(text):
    if text == "":
        return True
    try:
        datetime.strptime(text, "%H:%M")
    except ValueError:
        return False
    return True


def import_foods_rows(user_id, rows):
    """
    Add foods from CSV rows. Foods whose name already exists are skipped.
    Returns a tuple: (added_count, skipped_count, list_of_error_messages).
    """
    existing = calculations.get_food_names(models.load_foods(user_id))
    added = 0
    skipped = 0
    errors = []
    for number in range(len(rows)):
        row = rows[number]
        extras = {
            "fibre": _text(row, "fibre"),
            "sugar": _text(row, "sugar"),
            "sodium": _text(row, "sodium"),
            "serving_g": _text(row, "serving_g"),
            "diet_type": _text(row, "diet_type") or "non_vegetarian",
        }
        food, problems = calculations.validate_food_inputs(
            _text(row, "food_name"),
            _text(row, "category"),
            _text(row, "calories"),
            _text(row, "protein"),
            _text(row, "carbs"),
            _text(row, "fat"),
            existing,
            extras=extras,
        )
        if food is None:
            if any("already exists" in problem for problem in problems):
                skipped = skipped + 1
            else:
                errors.append("Row " + str(number + 2) + ": " + " ".join(problems))
            continue
        food["source"] = "imported"
        ok, message = models.add_food(user_id, food)
        if ok:
            existing.append(food["food_name"])
            added = added + 1
        else:
            skipped = skipped + 1
    return added, skipped, errors


def import_log_rows(user_id, rows):
    """
    Add food log entries from CSV rows.
    Returns a tuple: (added_count, list_of_error_messages). Rows with problems are skipped.
    """
    categories = {}
    for food in models.load_foods(user_id):
        categories[food["food_name"]] = food["category"]

    entries = []
    errors = []
    for number in range(len(rows)):
        row = rows[number]
        line = "Row " + str(number + 2) + ": "
        date_text = _text(row, "date")
        try:
            datetime.strptime(date_text, "%Y-%m-%d")
        except ValueError:
            errors.append(line + "date must look like 2026-12-31.")
            continue
        time_text = _text(row, "time")
        if not valid_time(time_text):
            errors.append(line + "time must look like 08:30.")
            continue
        food_name = _text(row, "food_name")
        if food_name == "":
            errors.append(line + "food name is empty.")
            continue
        quantity, quantity_error = calculations.validate_quantity(_text(row, "quantity"))
        if quantity_error != "":
            errors.append(line + quantity_error)
            continue

        values = {}
        bad_number = False
        for key in ("calories", "protein", "carbs", "fat"):
            number_value = calculations.to_number(_text(row, key))
            if number_value is None or number_value < 0:
                bad_number = True
            else:
                values[key] = number_value
        fibre, fibre_ok = _optional_number(row, "fibre")
        if bad_number or not fibre_ok:
            errors.append(line + "calories, protein, carbs and fat must be numbers of 0 or more.")
            continue

        category = _text(row, "category") or categories.get(food_name, "")
        source = _text(row, "source") or "imported"
        entries.append(
            {
                "date": date_text,
                "time": time_text,
                "food_name": food_name,
                "category": category,
                "quantity": quantity,
                "calories": values["calories"],
                "protein": values["protein"],
                "carbs": values["carbs"],
                "fat": values["fat"],
                "fibre": fibre,
                "source": source,
            }
        )
    added = models.insert_log_entries(user_id, entries)
    return added, errors


# Files from the first version of NutriTrack (CSV storage)
def read_legacy_settings(path):
    """The old settings.txt: lines like calorie_goal=2200, or just one number (the calorie goal)."""
    settings = {}
    try:
        with open(path, "r", encoding="utf-8") as file:
            text = file.read()
    except (FileNotFoundError, OSError, UnicodeDecodeError):
        return settings
    for line in text.splitlines():
        line = line.strip()
        if "=" in line:
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip()
        else:
            key, value = "calorie_goal", line
        if key == "display_name":
            settings["display_name"] = value[:30]
        elif key in calculations.TARGET_LIMITS:
            number = calculations.to_number(value)
            low, high = calculations.TARGET_LIMITS[key]
            if number is not None and low <= number <= high:
                settings[key] = int(number)
    return settings


def _read_file_rows(path):
    try:
        with open(path, "r", encoding="utf-8-sig", newline="") as file:
            return parse_csv_text(file.read())[0]
    except (FileNotFoundError, OSError, UnicodeDecodeError):
        return []


def legacy_files_exist(data_dir):
    for name in ("food_database.csv", "food_log.csv", "settings.txt"):
        if os.path.exists(os.path.join(data_dir, name)):
            return True
    return False


def import_legacy_files(user_id, data_dir):
    """
    Bring the data of the first NutriTrack version (food_database.csv, food_log.csv, settings.txt) into this account.
    Foods with the same name keep the values from the old file. Returns a dictionary with the counts.
    """
    summary = {"foods_added": 0, "foods_updated": 0, "log_added": 0, "settings": False}

    old_foods = _read_file_rows(os.path.join(data_dir, "food_database.csv"))
    new_rows = []
    for row in old_foods:
        name = _text(row, "food_name")
        existing = models.get_food(user_id, name) if name != "" else None
        numbers = {}
        for key in ("calories", "protein", "carbs", "fat"):
            numbers[key] = calculations.to_number(_text(row, key))
        if existing is None:
            new_rows.append(row)
        elif None not in numbers.values():
            changed = (
                existing["calories"] != numbers["calories"]
                or existing["protein"] != numbers["protein"]
                or existing["carbs"] != numbers["carbs"]
                or existing["fat"] != numbers["fat"]
            )
            if changed:
                updated = dict(existing)
                updated.update(numbers)
                if _text(row, "category") != "":
                    updated["category"] = _text(row, "category")
                models.update_food(user_id, name, updated)
                summary["foods_updated"] = summary["foods_updated"] + 1
    added, _, _ = import_foods_rows(user_id, new_rows)
    summary["foods_added"] = added

    old_log = _read_file_rows(os.path.join(data_dir, "food_log.csv"))
    if len(old_log) > 0:
        summary["log_added"] = import_log_rows(user_id, old_log)[0]

    old_settings = read_legacy_settings(os.path.join(data_dir, "settings.txt"))
    if len(old_settings) > 0:
        current = models.load_settings(user_id)
        current.update(old_settings)
        models.save_settings(user_id, current)
        summary["settings"] = True
    return summary
