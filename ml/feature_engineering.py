"""Build prediction features from past diary entries."""

import numpy as np

MIN_HISTORY = 3
FEATURE_NAMES = [
    "prev_1",
    "mean_3",
    "mean_7",
    "trend",
    "gap_days",
    "dow_1",
    "dow_2",
    "dow_3",
    "dow_4",
    "dow_5",
    "dow_6",
]
FEATURE_LABELS = {
    "prev_1": "Calories on the previous logged day",
    "mean_3": "Average of the last 3 logged days",
    "mean_7": "Average of the last 7 logged days",
    "trend": "Recent trend (3-day minus 7-day average)",
    "gap_days": "Days since the previous logged day",
    "dow_1": "Tuesday",
    "dow_2": "Wednesday",
    "dow_3": "Thursday",
    "dow_4": "Friday",
    "dow_5": "Saturday",
    "dow_6": "Sunday",
}


def daily_calorie_series(df, include_demo=False):
    """
    Total calories for every day that has logged food, oldest first.
    Returns (dates, values, info). Demo entries (source 'demo') are left out unless include_demo is True.
    info counts the real and demo days so the page can be honest about what the model used.
    """
    info = {"real_days": 0, "demo_days": 0, "used_days": 0, "used_demo": False}
    if len(df) == 0:
        return [], [], info
    is_demo = df["source"] == "demo"
    info["real_days"] = int(df[~is_demo]["date"].nunique())
    info["demo_days"] = int(df[is_demo]["date"].nunique())
    used = df if include_demo else df[~is_demo]
    info["used_demo"] = bool(include_demo and info["demo_days"] > 0)
    if len(used) == 0:
        return [], [], info
    totals = used.groupby("date")["calories"].sum().sort_index()
    dates = [timestamp.date() for timestamp in totals.index]
    values = [float(value) for value in totals.values]
    info["used_days"] = len(dates)
    return dates, values, info


def build_feature_row(history_dates, history_values, target_date):
    """The feature list for one target day, using only the history before it."""
    last_3 = history_values[-3:]
    last_7 = history_values[-7:]
    mean_3 = sum(last_3) / len(last_3)
    mean_7 = sum(last_7) / len(last_7)
    gap_days = (target_date - history_dates[-1]).days
    weekday = target_date.weekday()
    day_flags = [1.0 if weekday == number else 0.0 for number in range(1, 7)]
    return [history_values[-1], mean_3, mean_7, mean_3 - mean_7, float(gap_days)] + day_flags


def build_training_table(dates, values):
    """
    One row for every logged day that has at least MIN_HISTORY logged days before it.
    Returns a dictionary: dates (target days), X (features) and y (calories eaten on that day).
    """
    row_dates = []
    rows = []
    targets = []
    for position in range(MIN_HISTORY, len(values)):
        rows.append(build_feature_row(dates[:position], values[:position], dates[position]))
        targets.append(values[position])
        row_dates.append(dates[position])
    return {
        "dates": row_dates,
        "X": np.array(rows, dtype=float).reshape(len(rows), len(FEATURE_NAMES)),
        "y": np.array(targets, dtype=float),
    }
