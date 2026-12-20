from datetime import date

from modules import analytics, insights

TARGETS = {"calories": 2000, "protein": 100, "carbs": 250, "fat": 65}


def entry(
    entry_id,
    day,
    food,
    calories,
    protein=10.0,
    carbs=20.0,
    fat=5.0,
    fibre=None,
    category="Test",
    time="12:00",
    quantity=100.0,
):
    return {
        "entry_id": entry_id,
        "date": day,
        "time": time,
        "food_name": food,
        "category": category,
        "quantity": quantity,
        "calories": calories,
        "protein": protein,
        "carbs": carbs,
        "fat": fat,
        "fibre": fibre,
        "source": "manual",
    }


# 2026-11-30 is a Monday; 1 Dec Tuesday; 2 Dec Wednesday; 8 Dec Tuesday; 9 Dec Wednesday
ENTRIES = [
    entry(1, "2026-11-30", "Rice", 1000.0, protein=20, fibre=1.0, category="Grains", time="08:00"),
    entry(2, "2026-11-30", "Dal", 1000.0, protein=75, fibre=3.0, category="Pulses", time="13:00"),
    entry(3, "2026-12-01", "Rice", 1500.0, protein=30, category="Grains", time="19:00"),
    entry(4, "2026-12-02", "Rice", 2600.0, protein=120, category="Grains", time="23:30"),
    entry(
        5, "2026-12-08", "Paneer", 2100.0, protein=105, category="Dairy", time="02:30", quantity=50.0
    ),
    entry(6, "2026-12-09", "Khichdi", 1900.0, protein=95, category="", time=""),
]


def frame():
    return analytics.log_to_dataframe(ENTRIES)


def test_daily_frame_and_missing_fibre():
    daily = insights.daily_frame(frame())
    assert list(daily["calories"]) == [2000.0, 1500.0, 2600.0, 2100.0, 1900.0]
    assert daily["fibre"].iloc[0] == 4.0 and daily["fibre"].iloc[1] != daily["fibre"].iloc[1]
    assert len(insights.daily_frame(analytics.log_to_dataframe([]))) == 0


def test_trend_table_daily_weekly_monthly():
    daily = insights.trend_table(frame(), "Daily")
    assert len(daily) == 5 and daily["label"].iloc[0] == "Mon 30 Nov"
    weekly = insights.trend_table(frame(), "Weekly")
    assert list(weekly["calories"]) == [6100.0, 4000.0] and list(weekly["days_logged"]) == [3, 2]
    assert (
        round(weekly["avg_calories"].iloc[0], 1) == 2033.3
        and weekly["label"].iloc[1] == "Week of 07 Dec"
    )
    assert round(weekly["avg_protein"].iloc[0], 1) == 81.7
    monthly = insights.trend_table(frame(), "Monthly")
    assert list(monthly["label"]) == ["Nov 2026", "Dec 2026"] and list(monthly["calories"]) == [
        2000.0,
        8100.0,
    ]
    assert len(insights.trend_table(analytics.log_to_dataframe([]), "Weekly")) == 0


def test_consistency_scores():
    scores = insights.consistency_scores(insights.daily_frame(frame()), TARGETS)
    # 2000 within, 1500 below, 2600 above, 2100 within (+5%), 1900 within (-5%)
    assert (
        scores["calorie_within_days"] == 3
        and scores["calorie_below_days"] == 1
        and scores["calorie_above_days"] == 1
    )
    assert scores["calorie_consistency_pct"] == 60.0
    # protein >= 90 g: 95 yes, 30 no, 120 yes, 105 yes, 95 yes
    assert scores["protein_met_days"] == 4 and scores["protein_consistency_pct"] == 80.0
    assert (
        insights.consistency_scores(insights.daily_frame(analytics.log_to_dataframe([])), TARGETS)
        is None
    )


def test_weekday_pattern():
    pattern = insights.weekday_pattern(insights.daily_frame(frame()))
    assert pattern == [
        {"weekday": "Monday", "avg_calories": 2000.0, "days": 1},
        {"weekday": "Tuesday", "avg_calories": 1800.0, "days": 2},
        {"weekday": "Wednesday", "avg_calories": 2250.0, "days": 2},
    ]
    assert insights.weekday_pattern(insights.daily_frame(analytics.log_to_dataframe([]))) == []


def test_time_of_day_pattern_counts_after_midnight_as_night_and_skips_missing_times():
    rows, counted = insights.time_of_day_pattern(frame())
    by_part = {row["part"]: row for row in rows}
    assert counted == 5
    assert (
        by_part["Morning (5-11)"]["calories"] == 1000.0
        and by_part["Afternoon (11-16)"]["calories"] == 1000.0
    )
    assert (
        by_part["Evening (16-21)"]["calories"] == 1500.0
        and by_part["Night (21-5)"]["calories"] == 4700.0
    )
    assert (
        by_part["Night (21-5)"]["share_pct"] == 57.3 and by_part["Morning (5-11)"]["share_pct"] == 12.2
    )
    assert insights.time_of_day_pattern(analytics.log_to_dataframe([]))[1] == 0


def test_category_distribution():
    table = insights.category_distribution(frame())
    assert list(table["category"]) == ["Grains", "Dairy", "Uncategorised", "Pulses"]
    assert list(table["calories"]) == [5100.0, 2100.0, 1900.0, 1000.0]
    assert list(table["share_pct"]) == [50.5, 20.8, 18.8, 9.9] and table["share_pct"].sum() <= 100.1
    assert len(insights.category_distribution(analytics.log_to_dataframe([]))) == 0


def test_food_contribution_groups_small_foods_into_other():
    table = insights.food_contribution(frame(), top=2)
    assert list(table["food"]) == ["Rice", "Paneer", "Other foods"]
    assert list(table["calories"]) == [5100.0, 2100.0, 2900.0] and list(table["entries"]) == [3, 1, 2]
    assert list(table["share_pct"]) == [50.5, 20.8, 28.7]
    assert list(insights.food_contribution(frame(), top=10)["food"]) == [
        "Rice",
        "Paneer",
        "Khichdi",
        "Dal",
    ]


def test_highest_calorie_foods_use_calories_per_100_grams():
    rows = insights.highest_calorie_foods(frame(), 3)
    assert [row["food"] for row in rows] == ["Paneer", "Khichdi", "Rice"]
    assert rows[0] == {"food": "Paneer", "kcal_per_100g": 4200.0, "total_calories": 2100.0, "times": 1}
    assert (
        rows[2]["kcal_per_100g"] == 1700.0
        and insights.highest_calorie_foods(analytics.log_to_dataframe([])) == []
    )


def test_period_comparison():
    comparison = insights.period_comparison(frame(), date(2026, 12, 9), 7)
    assert comparison["this"]["days_logged"] == 2 and comparison["previous"]["days_logged"] == 3
    assert (
        comparison["this"]["avg_calories"] == 2000.0
        and comparison["previous"]["avg_calories"] == 2033.3
    )
    assert (
        comparison["change_pct"]["avg_calories"] == -1.6
        and comparison["change_pct"]["avg_protein"] == 22.4
    )
    assert comparison["this"]["start"] == date(2026, 12, 3) and comparison["previous"]["end"] == date(
        2026, 12, 2
    )
    nothing_before = insights.period_comparison(frame(), date(2026, 12, 9), 3)
    assert (
        nothing_before["previous"]["days_logged"] == 0
        and nothing_before["change_pct"]["avg_calories"] is None
    )
    empty = insights.period_comparison(analytics.log_to_dataframe([]), date(2026, 12, 9), 7)
    assert empty["this"]["avg_calories"] is None and empty["change_pct"]["avg_protein"] is None


def test_unusual_days_use_the_iqr_rule_and_need_a_week_of_data():
    import pandas as pd

    values = [1900.0, 2000.0, 2100.0, 2000.0, 1950.0, 2050.0, 2000.0, 5000.0, 1980.0]
    daily = pd.DataFrame({"date": pd.date_range("2026-12-01", periods=9), "calories": values})
    found, explanation = insights.unusual_days(daily)
    assert [(item["calories"], item["direction"]) for item in found] == [(5000.0, "high")]
    assert found[0]["date"] == date(2026, 12, 8) and "IQR" in explanation
    steady = pd.DataFrame(
        {"date": pd.date_range("2026-12-01", periods=9), "calories": [2000.0, 2010.0, 1990.0] * 3}
    )
    assert insights.unusual_days(steady)[0] == []
    few, message = insights.unusual_days(daily.head(3))
    assert few == [] and "At least 7" in message
