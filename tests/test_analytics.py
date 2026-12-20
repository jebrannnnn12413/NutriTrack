from datetime import date

from modules import analytics


def entry(
    entry_id, day, food, calories, protein=10.0, carbs=20.0, fat=5.0, quantity=100.0, time="12:00"
):
    return {
        "entry_id": entry_id,
        "date": day,
        "time": time,
        "food_name": food,
        "category": "Test",
        "quantity": quantity,
        "calories": calories,
        "protein": protein,
        "carbs": carbs,
        "fat": fat,
        "fibre": None,
        "source": "manual",
    }


ENTRIES = [
    entry(1, "2026-12-01", "Rice", 300),
    entry(2, "2026-12-01", "Dal", 200, time="13:00"),
    entry(3, "2026-12-02", "Rice", 800),
    entry(4, "2026-12-04", "Egg", 150, quantity=50.0),
    entry(5, "2026-12-08", "Rice", 400),
]


def frame():
    return analytics.log_to_dataframe(ENTRIES)


def test_empty_data_never_crashes():
    df = analytics.log_to_dataframe([])
    assert analytics.nutrient_totals(df) == (0.0, 0.0, 0.0, 0.0)
    assert len(analytics.daily_totals(df)) == 0 and len(analytics.weekly_totals(df)) == 0
    assert (
        analytics.most_calorie_dense_food(df) is None
        and analytics.top_foods(df) == []
        and analytics.recent_entries(df) == []
    )
    assert analytics.summary_stats(df)["highest_day"] is None
    assert "No food was logged" in analytics.build_report_text(
        df, date(2026, 12, 1), date(2026, 12, 7), 2000
    )


def test_totals_and_date_filter():
    df = frame()
    assert analytics.nutrient_totals(df)[0] == 1850.0
    one_day = analytics.filter_by_dates(df, date(2026, 12, 1), date(2026, 12, 1))
    assert analytics.nutrient_totals(one_day)[0] == 500.0
    assert len(analytics.filter_by_dates(df, date(2026, 12, 2), date(2026, 12, 4))) == 2


def test_calories_by_day_fills_missing_days_with_zero():
    days, values = analytics.calories_by_day(frame(), date(2026, 12, 1), date(2026, 12, 5))
    assert len(days) == 5 and values == [500.0, 800.0, 0.0, 150.0, 0.0]


def test_weekly_totals_start_on_monday():
    weekly = analytics.weekly_totals(frame())
    assert len(weekly) == 2
    assert str(weekly["week_start"].iloc[0].date()) == "2026-11-30"
    assert weekly["calories"].iloc[0] == 1450.0 and weekly["days_logged"].iloc[0] == 3
    assert round(weekly["avg_daily"].iloc[0], 1) == 483.3


def test_summary_stats():
    stats = analytics.summary_stats(frame())
    assert stats["days_logged"] == 4 and stats["entries"] == 5
    assert round(stats["avg_calories"], 1) == 462.5
    assert stats["highest_day"] == (date(2026, 12, 2), 800.0)
    assert stats["most_frequent"] == ("Rice", 3)


def test_dense_food_top_foods_and_recent():
    df = frame()
    assert (
        analytics.most_calorie_dense_food(df) == ("Egg", 300.0)
        or analytics.most_calorie_dense_food(df)[0] == "Rice"
    )
    assert analytics.top_foods(df, 1) == [("Rice", 3)]
    recent = analytics.recent_entries(df, 2)
    assert [r["entry_id"] for r in recent] == [5, 4]


def test_report_text_mentions_key_numbers():
    text = analytics.build_report_text(frame(), date(2026, 12, 1), date(2026, 12, 8), 2000)
    assert (
        "Days with food logged  : 4" in text
        and "Rice (3 times)" in text
        and "not medical advice" in text
    )
