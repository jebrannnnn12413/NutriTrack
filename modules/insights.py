"""Measures of logging consistency and intake variability."""

from datetime import timedelta

import pandas as pd

from modules import analytics

NUTRIENT_COLUMNS = ["calories", "protein", "carbs", "fat", "fibre"]
WEEKDAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
TOLERANCE = 0.10
PROTEIN_GOAL_SHARE = 0.90
MIN_DAYS_FOR_UNUSUAL = 7


def daily_frame(df):
    """One row per logged day with calories, protein, carbs, fat and fibre (fibre is NaN if unknown)."""
    columns = ["date"] + NUTRIENT_COLUMNS
    if len(df) == 0:
        return pd.DataFrame(columns=columns)
    grouped = df.groupby("date")
    daily = grouped[["calories", "protein", "carbs", "fat"]].sum()
    daily["fibre"] = grouped["fibre"].sum(min_count=1)
    return daily.reset_index().sort_values("date")


def trend_table(df, granularity="Daily"):
    """
    Totals per day, per week (starting Monday) or per month.
    Columns: period, label, the nutrients, days_logged and avg_<nutrient> (average per logged day).
    """
    columns = (
        ["period", "label"]
        + NUTRIENT_COLUMNS
        + ["days_logged"]
        + ["avg_calories", "avg_protein", "avg_carbs", "avg_fat", "avg_fibre"]
    )
    daily = daily_frame(df)
    if len(daily) == 0:
        return pd.DataFrame(columns=columns)

    if granularity == "Weekly":
        daily["period"] = daily["date"] - pd.to_timedelta(daily["date"].dt.day_of_week, unit="D")
        label_format = "Week of %d %b"
    elif granularity == "Monthly":
        daily["period"] = daily["date"].dt.to_period("M").dt.start_time
        label_format = "%b %Y"
    else:
        daily["period"] = daily["date"]
        label_format = "%a %d %b"

    grouped = daily.groupby("period")
    table = grouped[["calories", "protein", "carbs", "fat"]].sum()
    table["fibre"] = grouped["fibre"].sum(min_count=1)
    table["days_logged"] = grouped["date"].count()
    for nutrient in NUTRIENT_COLUMNS:  # average per logged day (fibre stays empty if unknown)
        table["avg_" + nutrient] = table[nutrient] / table["days_logged"]
    table = table.reset_index().sort_values("period")
    table["label"] = table["period"].dt.strftime(label_format)
    return table[columns]


def consistency_scores(daily, targets):
    """
    How well did the logged days match the targets?
    Returns a dictionary, or None when there are no logged days.
    """
    if len(daily) == 0:
        return None
    target = targets["calories"]
    below = within = above = 0
    protein_met = 0
    for index in range(len(daily)):
        ratio = daily["calories"].iloc[index] / target
        if ratio < 1 - TOLERANCE:
            below = below + 1
        elif ratio > 1 + TOLERANCE:
            above = above + 1
        else:
            within = within + 1
        if daily["protein"].iloc[index] >= PROTEIN_GOAL_SHARE * targets["protein"]:
            protein_met = protein_met + 1
    days = len(daily)
    return {
        "days_logged": days,
        "calorie_below_days": below,
        "calorie_within_days": within,
        "calorie_above_days": above,
        "calorie_consistency_pct": round(within / days * 100, 1),
        "protein_met_days": protein_met,
        "protein_consistency_pct": round(protein_met / days * 100, 1),
    }


def weekday_pattern(daily):
    """Average calories for each weekday (only weekdays that were logged). Returns a list of dictionaries."""
    rows = []
    if len(daily) == 0:
        return rows
    weekdays = daily["date"].dt.day_of_week
    for number in range(7):
        subset = daily[weekdays == number]
        if len(subset) > 0:
            rows.append(
                {
                    "weekday": WEEKDAY_NAMES[number],
                    "avg_calories": round(float(subset["calories"].mean()), 1),
                    "days": len(subset),
                }
            )
    return rows


def time_of_day_pattern(df):
    """Calories eaten in each part of the day, from the time of each entry (entries without a time are skipped)."""
    parts = [
        ("Morning (5-11)", 5, 11),
        ("Afternoon (11-16)", 11, 16),
        ("Evening (16-21)", 16, 21),
        ("Night (21-5)", 21, 29),
    ]
    totals = {name: 0.0 for name, _, _ in parts}
    counted = 0
    for index in range(len(df)):
        time_text = str(df["time"].iloc[index])
        if ":" not in time_text:
            continue
        hour = int(time_text.split(":")[0])
        if hour < 5:
            hour = hour + 24
        for name, start, end in parts:
            if start <= hour < end:
                totals[name] = totals[name] + float(df["calories"].iloc[index])
                counted = counted + 1
                break
    total = sum(totals.values())
    rows = []
    for name, _, _ in parts:
        share = round(totals[name] / total * 100, 1) if total > 0 else 0.0
        rows.append({"part": name, "calories": round(totals[name], 1), "share_pct": share})
    return rows, counted


def category_distribution(df):
    """Calories and entries per food category, largest first. Entries without a category are 'Uncategorised'."""
    if len(df) == 0:
        return pd.DataFrame(columns=["category", "calories", "entries", "share_pct"])
    working = df.copy()
    working["category"] = working["category"].fillna("").replace("", "Uncategorised")
    table = (
        working.groupby("category")
        .agg(calories=("calories", "sum"), entries=("entry_id", "count"))
        .reset_index()
    )
    table["share_pct"] = (table["calories"] / table["calories"].sum() * 100).round(1)
    return table.sort_values("calories", ascending=False).reset_index(drop=True)


def food_contribution(df, top=8):
    """How much of the total calories each food provides. Foods beyond `top` are combined as 'Other foods'."""
    if len(df) == 0:
        return pd.DataFrame(columns=["food", "calories", "entries", "share_pct"])
    table = (
        df.groupby("food_name")
        .agg(calories=("calories", "sum"), entries=("entry_id", "count"))
        .reset_index()
    )
    table = (
        table.rename(columns={"food_name": "food"})
        .sort_values("calories", ascending=False)
        .reset_index(drop=True)
    )
    total = table["calories"].sum()
    if len(table) > top:
        other = table.iloc[top:]
        table = table.iloc[:top]
        table = pd.concat(
            [
                table,
                pd.DataFrame(
                    [
                        {
                            "food": "Other foods",
                            "calories": other["calories"].sum(),
                            "entries": other["entries"].sum(),
                        }
                    ]
                ),
            ],
            ignore_index=True,
        )
    table["share_pct"] = (table["calories"] / total * 100).round(1)
    return table


def highest_calorie_foods(df, how_many=5):
    """Foods with the most calories per 100 g among the logged foods."""
    if len(df) == 0:
        return []
    working = df.copy()
    working["density"] = working["calories"] / working["quantity"] * 100
    grouped = (
        working.groupby("food_name")
        .agg(density=("density", "mean"), calories=("calories", "sum"), entries=("entry_id", "count"))
        .reset_index()
    )
    grouped = grouped.sort_values("density", ascending=False).head(how_many)
    rows = []
    for index in range(len(grouped)):
        rows.append(
            {
                "food": str(grouped["food_name"].iloc[index]),
                "kcal_per_100g": round(float(grouped["density"].iloc[index]), 1),
                "total_calories": round(float(grouped["calories"].iloc[index]), 1),
                "times": int(grouped["entries"].iloc[index]),
            }
        )
    return rows


def period_comparison(df, end_date, days):
    """The last `days` days (ending on end_date) compared with the `days` days before them."""
    this_start = end_date - timedelta(days=days - 1)
    previous_end = this_start - timedelta(days=1)
    previous_start = previous_end - timedelta(days=days - 1)
    result = {
        "days": days,
        "this": _period_summary(df, this_start, end_date),
        "previous": _period_summary(df, previous_start, previous_end),
        "change_pct": {},
    }
    for key in ("avg_calories", "avg_protein", "avg_carbs", "avg_fat"):
        before = result["previous"][key]
        now = result["this"][key]
        if before is None or now is None or before == 0:
            result["change_pct"][key] = None
        else:
            result["change_pct"][key] = round((now - before) / before * 100, 1)
    return result


def _period_summary(df, start, end):
    subset = analytics.filter_by_dates(df, start, end)
    summary = {
        "start": start,
        "end": end,
        "days_logged": 0,
        "avg_calories": None,
        "avg_protein": None,
        "avg_carbs": None,
        "avg_fat": None,
    }
    if len(subset) == 0:
        return summary
    daily = daily_frame(subset)
    summary["days_logged"] = len(daily)
    summary["avg_calories"] = round(float(daily["calories"].mean()), 1)
    summary["avg_protein"] = round(float(daily["protein"].mean()), 1)
    summary["avg_carbs"] = round(float(daily["carbs"].mean()), 1)
    summary["avg_fat"] = round(float(daily["fat"].mean()), 1)
    return summary


def unusual_days(daily):
    """
    Days with unusually high or low calories, using the IQR rule: a day is unusual when it lies more than
    1.5 x IQR below the first quartile or above the third quartile. Needs at least 7 logged days.
    Returns (list of dictionaries, explanation text).
    """
    if len(daily) < MIN_DAYS_FOR_UNUSUAL:
        return [], "At least " + str(
            MIN_DAYS_FOR_UNUSUAL
        ) + " logged days are needed to look for unusual days."
    first = float(daily["calories"].quantile(0.25))
    third = float(daily["calories"].quantile(0.75))
    spread = third - first
    low = first - 1.5 * spread
    high = third + 1.5 * spread
    found = []
    for index in range(len(daily)):
        calories = float(daily["calories"].iloc[index])
        if calories < low or calories > high:
            found.append(
                {
                    "date": daily["date"].iloc[index].date(),
                    "calories": round(calories, 1),
                    "direction": "high" if calories > high else "low",
                    "normal_low": round(low, 1),
                    "normal_high": round(high, 1),
                }
            )
    return found, "Usual range: " + str(round(max(low, 0))) + " to " + str(
        round(high)
    ) + " kcal (IQR rule)."
