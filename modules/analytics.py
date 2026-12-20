"""Aggregate diary entries by food and date."""

from datetime import timedelta

import pandas as pd

LOG_COLUMNS = [
    "entry_id",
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
NUTRIENT_COLUMNS = ["calories", "protein", "carbs", "fat"]


def log_to_dataframe(entries):
    """Turn the list of log entries into a Pandas DataFrame."""
    if len(entries) == 0:
        df = pd.DataFrame(columns=LOG_COLUMNS)
        df["date"] = pd.to_datetime(df["date"])
        return df
    df = pd.DataFrame(entries)
    df["date"] = pd.to_datetime(df["date"])
    return df


def filter_by_dates(df, start_date, end_date):
    """Keep only the rows between start_date and end_date (both included)."""
    after_start = df["date"] >= pd.Timestamp(start_date)
    before_end = df["date"] <= pd.Timestamp(end_date)
    return df[after_start & before_end]


def nutrient_totals(df):
    """Return a tuple with the total (calories, protein, carbs, fat)."""
    if len(df) == 0:
        return (0.0, 0.0, 0.0, 0.0)
    return (
        float(df["calories"].sum()),
        float(df["protein"].sum()),
        float(df["carbs"].sum()),
        float(df["fat"].sum()),
    )


def daily_totals(df):
    """One row per day with the total calories, protein, carbs and fat."""
    if len(df) == 0:
        return pd.DataFrame(columns=["date"] + NUTRIENT_COLUMNS)
    totals = df.groupby("date")[NUTRIENT_COLUMNS].sum().reset_index()
    return totals.sort_values("date")


def calories_by_day(df, start_date, end_date):
    """
    Calories for EVERY day between start_date and end_date.
    Days without any food get 0. Returns two lists: (days, calories).
    """
    totals = daily_totals(df)
    lookup = {}
    for index in range(len(totals)):
        day = totals["date"].iloc[index].date()
        lookup[day] = float(totals["calories"].iloc[index])

    days = []
    values = []
    current = start_date
    while current <= end_date:
        days.append(current)
        values.append(lookup.get(current, 0.0))
        current = current + timedelta(days=1)
    return days, values


def weekly_totals(df):
    """
    One row per week (weeks start on Monday) with total calories,
    number of days logged and the average calories per logged day.
    """
    columns = ["week_start", "calories", "days_logged", "avg_daily"]
    if len(df) == 0:
        return pd.DataFrame(columns=columns)

    totals = daily_totals(df)
    totals["week_start"] = totals["date"] - pd.to_timedelta(totals["date"].dt.day_of_week, unit="D")
    weekly = (
        totals.groupby("week_start")
        .agg(
            calories=("calories", "sum"),
            days_logged=("date", "count"),
        )
        .reset_index()
    )
    weekly["avg_daily"] = weekly["calories"] / weekly["days_logged"]
    return weekly.sort_values("week_start")


def recent_entries(df, how_many=6):
    """The newest log entries (newest date and time first) as a list of dictionaries."""
    if len(df) == 0:
        return []
    newest = df.sort_values(["date", "time", "entry_id"], ascending=False).head(how_many)
    return newest.to_dict("records")


def most_calorie_dense_food(df):
    """The logged food with the most calories per 100 g. Returns (name, kcal) or None."""
    if len(df) == 0:
        return None
    density = df["calories"] / df["quantity"] * 100
    best_position = density.values.argmax()
    return (str(df["food_name"].iloc[best_position]), float(density.values[best_position]))


def top_foods(df, how_many=5):
    """The most frequently logged foods. Returns a list of (food name, times) tuples."""
    if len(df) == 0:
        return []
    counts = df["food_name"].value_counts().head(how_many)
    result = []
    for name in counts.index:
        result.append((str(name), int(counts[name])))
    return result


def summary_stats(df):
    """Collect the main analytics numbers in one dictionary."""
    stats = {
        "entries": len(df),
        "days_logged": 0,
        "avg_calories": 0.0,
        "avg_protein": 0.0,
        "avg_carbs": 0.0,
        "avg_fat": 0.0,
        "highest_day": None,
        "most_frequent": None,
    }
    if len(df) == 0:
        return stats

    totals = daily_totals(df)
    stats["days_logged"] = len(totals)
    stats["avg_calories"] = float(totals["calories"].mean())
    stats["avg_protein"] = float(totals["protein"].mean())
    stats["avg_carbs"] = float(totals["carbs"].mean())
    stats["avg_fat"] = float(totals["fat"].mean())

    best = totals["calories"].values.argmax()
    stats["highest_day"] = (totals["date"].iloc[best].date(), float(totals["calories"].iloc[best]))

    foods = top_foods(df, 1)
    if len(foods) > 0:
        stats["most_frequent"] = foods[0]
    return stats


def build_report_text(df, start_date, end_date, goal):
    """Create a plain-text nutrition report for the chosen dates."""
    stats = summary_stats(df)
    totals = daily_totals(df)
    lines = []
    lines.append("NUTRITRACK - NUTRITION REPORT")
    lines.append("=" * 52)
    lines.append("Period : " + start_date.strftime("%d %b %Y") + " to " + end_date.strftime("%d %b %Y"))
    lines.append("Daily calorie goal : " + str(round(goal)) + " kcal")
    lines.append("")

    if len(df) == 0:
        lines.append("No food was logged in this period.")
    else:
        lines.append("SUMMARY")
        lines.append("-" * 52)
        lines.append("Days with food logged  : " + str(stats["days_logged"]))
        lines.append("Total food entries     : " + str(stats["entries"]))
        lines.append("Average calories / day : " + str(round(stats["avg_calories"])) + " kcal")
        lines.append("Average protein / day  : " + str(round(stats["avg_protein"], 1)) + " g")
        lines.append("Average carbs / day    : " + str(round(stats["avg_carbs"], 1)) + " g")
        lines.append("Average fat / day      : " + str(round(stats["avg_fat"], 1)) + " g")
        day, calories = stats["highest_day"]
        lines.append(
            "Highest calorie day    : "
            + day.strftime("%d %b %Y")
            + " ("
            + str(round(calories))
            + " kcal)"
        )
        name, times = stats["most_frequent"]
        lines.append("Most frequent food     : " + name + " (" + str(times) + " times)")
        lines.append("")
        lines.append("DAY BY DAY")
        lines.append("-" * 52)
        for index in range(len(totals)):
            row = totals.iloc[index]
            lines.append(
                row["date"].strftime("%d %b %Y")
                + "  "
                + str(round(row["calories"])).rjust(5)
                + " kcal   P "
                + str(round(row["protein"], 1)).rjust(6)
                + " g   C "
                + str(round(row["carbs"], 1)).rjust(6)
                + " g   F "
                + str(round(row["fat"], 1)).rjust(6)
                + " g"
            )

    lines.append("")
    lines.append("Note: nutrition values are approximate estimates, not medical advice.")
    return "\n".join(lines)
