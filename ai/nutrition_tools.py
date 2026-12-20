"""Calculate diary facts for assistant responses."""

import re
from datetime import timedelta

from modules import analytics

NUTRIENTS = ["calories", "protein", "carbs", "fat"]
UNITS = {"calories": "kcal", "protein": "g", "carbs": "g", "fat": "g", "fibre": "g"}
NAMES = {
    "calories": "calories",
    "protein": "protein",
    "carbs": "carbohydrates",
    "fat": "fat",
    "fibre": "fibre",
}


def period_totals(df, start, end, label=""):
    """Totals of everything eaten between two dates (both included)."""
    subset = analytics.filter_by_dates(df, start, end)
    totals = {
        "label": label,
        "start": start.isoformat(),
        "end": end.isoformat(),
        "entries": len(subset),
        "days_logged": 0,
    }
    for key in NUTRIENTS:
        totals[key] = round(float(subset[key].sum()), 1) if len(subset) > 0 else 0.0
    totals["fibre"] = None
    if len(subset) > 0:
        totals["days_logged"] = int(subset["date"].nunique())
        if subset["fibre"].notna().any():
            totals["fibre"] = round(float(subset["fibre"].sum()), 1)
    return totals


def today_totals(df, today):
    return period_totals(df, today, today, "today")


def yesterday_totals(df, today):
    day = today - timedelta(days=1)
    return period_totals(df, day, day, "yesterday")


def weekly_totals(df, today):
    """The last 7 days, including today."""
    return period_totals(df, today - timedelta(days=6), today, "last 7 days")


def monthly_totals(df, today):
    """From the 1st of this month until today."""
    return period_totals(df, today.replace(day=1), today, "this month so far")


def average_daily_intake(df, start, end):
    """Average per day, counting only the days on which something was logged."""
    subset = analytics.filter_by_dates(df, start, end)
    result = {
        "start": start.isoformat(),
        "end": end.isoformat(),
        "days_logged": 0,
        "calories": None,
        "protein": None,
        "carbs": None,
        "fat": None,
    }
    if len(subset) == 0:
        return result
    daily = analytics.daily_totals(subset)
    result["days_logged"] = len(daily)
    for key in NUTRIENTS:
        result[key] = round(float(daily[key].mean()), 1)
    return result


def most_frequent_foods(df, how_many=5):
    return [{"food": name, "times": times} for name, times in analytics.top_foods(df, how_many)]


def recent_entries(df, how_many=5):
    rows = []
    for entry in analytics.recent_entries(df, how_many):
        rows.append(
            {
                "date": entry["date"].date().isoformat(),
                "time": entry["time"],
                "food": entry["food_name"],
                "quantity_g": round(float(entry["quantity"]), 1),
                "calories": round(float(entry["calories"]), 1),
            }
        )
    return rows


def get_targets(settings):
    """The user's daily targets from their saved settings."""
    return {
        "calories": settings["calorie_goal"],
        "protein": settings["protein_goal"],
        "carbs": settings["carbs_goal"],
        "fat": settings["fat_goal"],
    }


def compare_with_targets(totals, targets):
    """For each nutrient: consumed, target, remaining, percentage and a simple status."""
    rows = []
    for key in NUTRIENTS:
        consumed = totals[key]
        target = targets[key]
        percent = round(consumed / target * 100, 1) if target > 0 else 0.0
        if percent < 90:
            status = "below target"
        elif percent <= 110:
            status = "on target"
        else:
            status = "above target"
        rows.append(
            {
                "nutrient": key,
                "consumed": consumed,
                "target": target,
                "remaining": round(target - consumed, 1),
                "percent": percent,
                "status": status,
            }
        )
    return rows


def remaining_nutrients(totals, targets):
    """Target minus consumed for each nutrient (negative means above the target)."""
    return {key: round(targets[key] - totals[key], 1) for key in NUTRIENTS}


def compare_weeks(df, today):
    """The last 7 days compared with the 7 days before them."""
    this_week = weekly_totals(df, today)
    end_last = today - timedelta(days=7)
    last_week = period_totals(df, end_last - timedelta(days=6), end_last, "the 7 days before")
    change = {}
    for key in NUTRIENTS:
        change[key] = round(this_week[key] - last_week[key], 1)
    return {"this_week": this_week, "last_week": last_week, "change": change}


# Turning the results into text
def _amount(value, key):
    if value is None:
        return "not available"
    return str(value) + " " + UNITS[key]


def _totals_line(totals):
    if totals["entries"] == 0:
        return (
            totals["label"] + " (" + totals["start"] + " to " + totals["end"] + "): nothing was logged."
        )
    text = (
        totals["label"]
        + " ("
        + totals["start"]
        + " to "
        + totals["end"]
        + "): "
        + str(totals["entries"])
        + " entries on "
        + str(totals["days_logged"])
        + " day(s); calories "
        + _amount(totals["calories"], "calories")
        + ", protein "
        + _amount(totals["protein"], "protein")
        + ", carbohydrates "
        + _amount(totals["carbs"], "carbs")
        + ", fat "
        + _amount(totals["fat"], "fat")
    )
    if totals["fibre"] is not None:
        text = text + ", fibre " + _amount(totals["fibre"], "fibre") + " (only foods with known fibre)"
    return text + "."


def facts_to_text(facts, hide=()):
    """Write all collected facts as readable lines. This text is sent to the model and also used as a fallback answer.
    `hide` lists fact names to leave out (used so a fallback answer is not cluttered)."""
    lines = []
    for name in ("today", "yesterday", "week", "month"):
        if name in facts:
            lines.append(_totals_line(facts[name]))
    if "average" in facts:
        average = facts["average"]
        if average["days_logged"] == 0:
            lines.append("Average per logged day: no data in this period.")
        else:
            lines.append(
                "Average per logged day ("
                + average["start"]
                + " to "
                + average["end"]
                + ", "
                + str(average["days_logged"])
                + " days): calories "
                + str(average["calories"])
                + " kcal, protein "
                + str(average["protein"])
                + " g, carbohydrates "
                + str(average["carbs"])
                + " g, fat "
                + str(average["fat"])
                + " g."
            )
    if "targets" in facts and "targets" not in hide:
        targets = facts["targets"]
        lines.append(
            "Daily targets: calories "
            + str(targets["calories"])
            + " kcal, protein "
            + str(targets["protein"])
            + " g, carbohydrates "
            + str(targets["carbs"])
            + " g, fat "
            + str(targets["fat"])
            + " g."
        )
    if "comparison" in facts:
        for row in facts["comparison"]:
            direction = (
                "remaining " + str(row["remaining"])
                if row["remaining"] >= 0
                else "over by " + str(abs(row["remaining"]))
            )
            lines.append(
                NAMES[row["nutrient"]].capitalize()
                + " "
                + facts.get("comparison_label", "today")
                + ": "
                + str(row["consumed"])
                + " of "
                + str(row["target"])
                + " "
                + UNITS[row["nutrient"]]
                + " ("
                + str(row["percent"])
                + "%, "
                + row["status"]
                + ", "
                + direction
                + ")."
            )
    if "week_comparison" in facts:
        comparison = facts["week_comparison"]
        this_week, last_week, change = (
            comparison["this_week"],
            comparison["last_week"],
            comparison["change"],
        )
        lines.append(
            "Last 7 days: calories "
            + str(this_week["calories"])
            + " kcal, protein "
            + str(this_week["protein"])
            + " g. The 7 days before: calories "
            + str(last_week["calories"])
            + " kcal, protein "
            + str(last_week["protein"])
            + " g. Change in calories: "
            + str(change["calories"])
            + " kcal; change in protein: "
            + str(change["protein"])
            + " g."
        )
    if "frequent_foods" in facts:
        if len(facts["frequent_foods"]) == 0:
            lines.append("Most frequent foods: nothing logged yet.")
        else:
            items = [
                item["food"] + " (" + str(item["times"]) + " times)" for item in facts["frequent_foods"]
            ]
            lines.append("Most frequently logged foods: " + ", ".join(items) + ".")
    if "recent" in facts:
        if len(facts["recent"]) == 0:
            lines.append("Recent entries: nothing logged yet.")
        else:
            items = [
                item["date"]
                + " "
                + item["time"]
                + " "
                + item["food"]
                + " "
                + str(item["quantity_g"])
                + " g ("
                + str(item["calories"])
                + " kcal)"
                for item in facts["recent"]
            ]
            lines.append("Recent entries: " + "; ".join(items) + ".")
    if "suggested_foods" in facts:
        if len(facts["suggested_foods"]) == 0:
            lines.append("Suggested foods: none fit your remaining calories and preferences.")
        else:
            for item in facts["suggested_foods"]:
                lines.append("Suggested food: " + item["food_name"] + " - " + item["reason"] + ".")
    return "\n".join(lines)


# Checking that an AI answer only uses numbers that came from the facts
NUMBER_PATTERN = re.compile(r"(\d+(?:\.\d+)?)(\s*(?:g|kg|mg|kcal|calories|grams|%))?", re.IGNORECASE)


def _remove_separators(text):
    """1,234.5 -> 1234.5 and drop list markers such as '1.' and citations such as [S2]."""
    text = re.sub(r"\[S\d+\]", " ", text)
    text = re.sub(r"(?m)^\s*\d+[.)]\s+", " ", text)
    return re.sub(r"(?<=\d),(?=\d{3})", "", text)


def numbers_in(text):
    """All numbers in a text as a list of (value, has_unit)."""
    found = []
    for match in NUMBER_PATTERN.finditer(_remove_separators(text)):
        found.append((float(match.group(1)), match.group(2) is not None))
    return found


def numbers_are_grounded(reply, allowed_texts):
    """
    True if every number with a unit (and every number above 10) in the reply also appears in the allowed texts
    (the facts, the question, the knowledge-base passages). Numbers may differ by up to 0.5 because the model
    is allowed to round, for example 82.3 g -> 82 g.
    """
    allowed = []
    for text in allowed_texts:
        for value, _ in numbers_in(text):
            allowed.append(value)
    for value, has_unit in numbers_in(reply):
        if not has_unit and value <= 10:
            continue
        if not any(abs(value - known) <= 0.5 for known in allowed):
            return False
    return True
