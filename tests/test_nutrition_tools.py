from datetime import date

from ai import nutrition_tools as tools
from modules import analytics

TODAY = date(2026, 12, 10)


def entry(entry_id, day, food, calories, protein, carbs=10.0, fat=5.0, fibre=None, time="12:00"):
    return {
        "entry_id": entry_id,
        "date": day,
        "time": time,
        "food_name": food,
        "category": "Test",
        "quantity": 100.0,
        "calories": calories,
        "protein": protein,
        "carbs": carbs,
        "fat": fat,
        "fibre": fibre,
        "source": "manual",
    }


ENTRIES = [
    entry(1, "2026-12-10", "Oats", 389.0, 16.9, 66.3, 6.9, fibre=10.6, time="08:00"),
    entry(2, "2026-12-10", "Milk", 124.0, 6.4, 9.6, 6.6, fibre=0.0, time="09:00"),
    entry(3, "2026-12-09", "Dal", 236.0, 13.0, 32.0, 6.0, time="13:00"),
    entry(4, "2026-12-09", "Rice", 234.0, 4.9, 50.4, 0.5, time="14:00"),
    entry(5, "2026-12-05", "Dal", 118.0, 6.5, 16.0, 3.0),
    entry(6, "2026-12-01", "Dal", 118.0, 6.5, 16.0, 3.0),
    entry(7, "2026-11-30", "Rice", 130.0, 2.7, 28.0, 0.3),
    entry(8, "2026-11-28", "Rice", 130.0, 2.7, 28.0, 0.3),
]
TARGETS = {"calories": 2000, "protein": 100, "carbs": 250, "fat": 65}


def frame():
    return analytics.log_to_dataframe(ENTRIES)


def test_today_and_yesterday_totals():
    today = tools.today_totals(frame(), TODAY)
    assert today["entries"] == 2 and today["days_logged"] == 1
    assert (
        today["calories"] == 513.0
        and today["protein"] == 23.3
        and today["carbs"] == 75.9
        and today["fat"] == 13.5
    )
    assert today["fibre"] == 10.6
    yesterday = tools.yesterday_totals(frame(), TODAY)
    assert (
        yesterday["calories"] == 470.0 and yesterday["protein"] == 17.9 and yesterday["fibre"] is None
    )


def test_days_without_entries_give_zero_and_never_crash():
    empty = analytics.log_to_dataframe([])
    for result in (
        tools.today_totals(empty, TODAY),
        tools.weekly_totals(empty, TODAY),
        tools.monthly_totals(empty, TODAY),
    ):
        assert result["entries"] == 0 and result["calories"] == 0.0 and result["fibre"] is None
    assert tools.average_daily_intake(empty, TODAY, TODAY)["calories"] is None
    assert tools.most_frequent_foods(empty) == [] and tools.recent_entries(empty) == []
    assert tools.compare_weeks(empty, TODAY)["change"]["calories"] == 0.0
    assert tools.period_totals(frame(), date(2020, 1, 1), date(2020, 1, 2))["entries"] == 0


def test_weekly_and_monthly_windows():
    week = tools.weekly_totals(frame(), TODAY)
    assert week["start"] == "2026-12-04" and week["end"] == "2026-12-10"
    assert week["entries"] == 5 and week["days_logged"] == 3 and week["calories"] == 1101.0
    month = tools.monthly_totals(frame(), TODAY)
    assert month["start"] == "2026-12-01" and month["entries"] == 6 and month["calories"] == 1219.0


def test_average_counts_only_logged_days():
    average = tools.average_daily_intake(frame(), date(2026, 12, 1), TODAY)
    assert average["days_logged"] == 4
    assert average["calories"] == 304.8


def test_most_frequent_and_recent_entries():
    top = tools.most_frequent_foods(frame(), 2)
    assert (
        sorted(item["food"] for item in top) == ["Dal", "Rice"]
        and top[0]["times"] == 3
        and top[1]["times"] == 3
    )
    recent = tools.recent_entries(frame(), 2)
    assert [item["food"] for item in recent] == ["Milk", "Oats"]
    assert recent[0] == {
        "date": "2026-12-10",
        "time": "09:00",
        "food": "Milk",
        "quantity_g": 100.0,
        "calories": 124.0,
    }


def test_targets_come_from_settings():
    settings = {
        "calorie_goal": 2200,
        "protein_goal": 110,
        "carbs_goal": 270,
        "fat_goal": 70,
        "display_name": "x",
    }
    assert tools.get_targets(settings) == {"calories": 2200, "protein": 110, "carbs": 270, "fat": 70}


def test_compare_with_targets_status_and_remaining():
    totals = {"calories": 1000.0, "protein": 100.0, "carbs": 275.0, "fat": 90.0}
    rows = {row["nutrient"]: row for row in tools.compare_with_targets(totals, TARGETS)}
    assert (
        rows["calories"]["status"] == "below target"
        and rows["calories"]["remaining"] == 1000.0
        and rows["calories"]["percent"] == 50.0
    )
    assert rows["protein"]["status"] == "on target" and rows["protein"]["remaining"] == 0.0
    assert rows["carbs"]["status"] == "on target" and rows["carbs"]["remaining"] == -25.0
    assert rows["fat"]["status"] == "above target" and rows["fat"]["remaining"] == -25.0
    assert tools.remaining_nutrients(totals, TARGETS) == {
        "calories": 1000.0,
        "protein": 0.0,
        "carbs": -25.0,
        "fat": -25.0,
    }


def test_compare_weeks():
    comparison = tools.compare_weeks(frame(), TODAY)
    assert comparison["this_week"]["start"] == "2026-12-04"
    assert (
        comparison["last_week"]["start"] == "2026-11-27"
        and comparison["last_week"]["end"] == "2026-12-03"
    )
    assert comparison["last_week"]["entries"] == 3 and comparison["last_week"]["calories"] == 378.0
    assert comparison["this_week"]["calories"] == 1101.0 and comparison["change"]["calories"] == 723.0


def test_facts_to_text_contains_the_numbers_and_can_hide_targets():
    facts = {
        "today": tools.today_totals(frame(), TODAY),
        "targets": TARGETS,
        "comparison": tools.compare_with_targets(tools.today_totals(frame(), TODAY), TARGETS),
    }
    text = tools.facts_to_text(facts)
    assert (
        "513.0 kcal" in text
        and "Daily targets" in text
        and "Protein today: 23.3 of 100" in text
        and "remaining 76.7" in text
    )
    assert "Daily targets" not in tools.facts_to_text(facts, hide=("targets",))
    assert "nothing was logged" in tools.facts_to_text(
        {"yesterday": tools.yesterday_totals(analytics.log_to_dataframe([]), TODAY)}
    )


def test_number_grounding_guard():
    facts = "today: protein 82.3 g, calories 1234.0 kcal. Protein today: 82.3 of 110 g (74.8%)"
    assert tools.numbers_are_grounded("You ate 82 g of protein.", [facts])
    assert tools.numbers_are_grounded("You had 1,234 kcal, which is 75% of the goal.", [facts])
    assert not tools.numbers_are_grounded("You ate 95 g of protein.", [facts])
    assert not tools.numbers_are_grounded("About 2000 kcal today.", [facts])
    assert tools.numbers_are_grounded("Try 3 meals a day.\n1. Eat dal\n2. Eat curd [S2]", [facts])
    assert tools.numbers_are_grounded(
        "Aim for 0.8 g per kg.", [facts, "WHO suggests 0.8 grams of protein per kilogram"]
    )
    assert tools.numbers_in("1,234.5 kcal and 20%") == [(1234.5, True), (20.0, True)]
