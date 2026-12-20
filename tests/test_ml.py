from datetime import date, timedelta

import numpy as np

from ml import calorie_prediction as cp
from ml import feature_engineering as fe
from ml import model_evaluation as ev
from modules import analytics


def entry(entry_id, day, calories, source="manual"):
    return {
        "entry_id": entry_id,
        "date": day.isoformat(),
        "time": "12:00",
        "food_name": "Meal",
        "category": "Test",
        "quantity": 100.0,
        "calories": calories,
        "protein": 50.0,
        "carbs": 200.0,
        "fat": 60.0,
        "fibre": None,
        "source": source,
    }


def synthetic_log(days=60, seed=7, source="manual", gap_every=None, start=date(2026, 9, 1)):
    """Test data with a learnable pattern: weekends are about 450 kcal higher, plus random noise."""
    generator = np.random.default_rng(seed)
    entries = []
    for number in range(days):
        day = start + timedelta(days=number)
        if gap_every is not None and number % gap_every == gap_every - 1:
            continue
        calories = 2000 + (450 if day.weekday() >= 5 else 0) + float(generator.normal(0, 80))
        entries.append(entry(len(entries) + 1, day, round(calories, 1), source))
    return analytics.log_to_dataframe(entries)


def test_series_leaves_out_demo_data_unless_asked_and_counts_days():
    entries = [
        entry(1, date(2026, 12, 1), 2000.0),
        entry(2, date(2026, 12, 1), 500.0),
        entry(3, date(2026, 12, 2), 1800.0),
        entry(4, date(2026, 12, 3), 2500.0, "demo"),
    ]
    df = analytics.log_to_dataframe(entries)
    dates, values, info = fe.daily_calorie_series(df)
    assert dates == [date(2026, 12, 1), date(2026, 12, 2)] and values == [2500.0, 1800.0]
    assert info == {"real_days": 2, "demo_days": 1, "used_days": 2, "used_demo": False}
    dates, values, info = fe.daily_calorie_series(df, include_demo=True)
    assert len(dates) == 3 and info["used_demo"] is True and info["used_days"] == 3
    assert fe.daily_calorie_series(analytics.log_to_dataframe([]))[:2] == ([], [])


def test_feature_row_uses_only_the_given_history():
    dates = [date(2026, 12, 1) + timedelta(days=n) for n in range(4)]
    values = [2000.0, 1800.0, 2200.0, 2100.0]
    row = fe.build_feature_row(dates, values, date(2026, 12, 5))
    assert len(row) == len(fe.FEATURE_NAMES) == 11
    assert row[0] == 2100.0
    assert abs(row[1] - 6100 / 3) < 1e-9 and row[2] == 2025.0
    assert abs(row[3] - (6100 / 3 - 2025.0)) < 1e-9 and row[4] == 1.0
    assert row[5:] == [0.0, 0.0, 0.0, 0.0, 1.0, 0.0]
    assert fe.build_feature_row(dates, values, date(2026, 12, 7))[4] == 3.0
    assert fe.build_feature_row(dates, values, date(2026, 12, 7))[5:] == [0.0] * 6


def test_training_table_never_uses_future_values():
    dates = [date(2026, 12, 1) + timedelta(days=n) for n in range(10)]
    values = [2000.0 + 10 * n for n in range(10)]
    table = fe.build_training_table(dates, values)
    assert (
        table["X"].shape == (7, 11) and list(table["y"]) == values[3:] and table["dates"][0] == dates[3]
    )
    for position in range(3, 10):
        changed = list(values)
        changed[position] = changed[position] + 500.0
        other = fe.build_training_table(dates, changed)
        row = position - 3
        assert np.array_equal(other["X"][row], table["X"][row])
        assert other["y"][row] == table["y"][row] + 500.0
        if row > 0:
            assert np.array_equal(other["X"][:row], table["X"][:row])
    assert fe.build_training_table(dates[:3], values[:3])["X"].shape == (0, 11)


def test_missing_days_are_gaps_not_zeros():
    df = synthetic_log(days=30, gap_every=5)
    dates, values, _ = fe.daily_calorie_series(df)
    assert len(dates) == 24 and min(values) > 1500
    table = fe.build_training_table(dates, values)
    gap_column = fe.FEATURE_NAMES.index("gap_days")
    assert 2.0 in set(table["X"][:, gap_column]) and 1.0 in set(table["X"][:, gap_column])


def test_split_is_time_ordered_with_a_minimum_test_size():
    assert (
        ev.split_sizes(25) == (20, 5)
        and ev.split_sizes(100) == (80, 20)
        and ev.split_sizes(30) == (24, 6)
    )
    assert ev.split_sizes(8) == (3, 5)


def test_error_metrics_match_hand_calculation():
    metrics = ev.error_metrics([100, 200, 300], [110, 190, 330])
    assert abs(metrics["mae"] - 50 / 3) < 1e-9
    assert abs(metrics["rmse"] - (1100 / 3) ** 0.5) < 1e-9
    assert abs(metrics["r2"] - (1 - 1100 / 20000)) < 1e-9
    assert ev.error_metrics([100, 100, 100], [90, 100, 110])["r2"] is None
    assert ev.error_metrics([100], [90])["r2"] is None
    assert ev.error_metrics([1, 2, 3], [3, 2, 1])["r2"] < 0


class PlusHundred:
    """A pretend model: predicts the previous day's calories + 100."""

    def predict(self, features):
        return features[:, 0] + 100.0


class AlwaysNegative:
    def predict(self, features):
        return np.full(len(features), -50.0)


def test_forecast_feeds_each_prediction_into_the_next_day():
    dates = [date(2026, 12, 1) + timedelta(days=n) for n in range(10)]
    values = [2000.0] * 10
    forecast_dates, forecast_values = cp.forecast_future(PlusHundred(), dates, values, 7)
    assert forecast_values == [2100.0, 2200.0, 2300.0, 2400.0, 2500.0, 2600.0, 2700.0]
    assert forecast_dates[0] == date(2026, 12, 11) and forecast_dates[-1] == date(2026, 12, 17)
    assert cp.forecast_future(AlwaysNegative(), dates, values, 3)[1] == [0.0, 0.0, 0.0]


def test_too_little_data_gives_an_explanation_not_a_prediction():
    result = cp.run_pipeline(synthetic_log(days=20))
    assert (
        result["status"] == "insufficient_data"
        and "8 more" in result["message"]
        and "forecast_values" not in result
    )
    empty = cp.run_pipeline(analytics.log_to_dataframe([]))
    assert empty["status"] == "insufficient_data" and "0 logged" in empty["message"]


def test_demo_data_is_never_used_unless_requested():
    demo_only = synthetic_log(days=40, source="demo")
    refused = cp.run_pipeline(demo_only)
    assert (
        refused["status"] == "insufficient_data"
        and refused["info"]["real_days"] == 0
        and refused["info"]["demo_days"] == 40
    )
    allowed = cp.run_pipeline(demo_only, include_demo=True)
    assert allowed["status"] == "ok" and allowed["info"]["used_demo"] is True


def test_pipeline_trains_evaluates_and_forecasts():
    result = cp.run_pipeline(synthetic_log(days=60))
    assert result["status"] == "ok" and result["info"]["used_demo"] is False
    assert result["train_rows"] + result["test_rows"] == 57 and result["test_rows"] == 11
    assert result["train_end"] < result["test_dates"][0]
    assert result["test_dates"] == result["dates"][-result["test_rows"] :]
    assert result["test_dates"] == sorted(result["test_dates"])
    names = [row["model"] for row in result["comparison"]]
    assert names == [cp.BASELINE_PREVIOUS, cp.BASELINE_MEAN, cp.LINEAR, cp.FOREST]
    for row in result["comparison"]:
        assert row["mae"] > 0 and row["rmse"] >= row["mae"]
    actual = np.array(result["test_actual"])
    best_prediction = np.array(result["test_predictions"][result["best_model"]])
    assert abs(result["best_mae"] - float(np.mean(np.abs(actual - best_prediction)))) < 1e-9
    by_name = {row["model"]: row for row in result["comparison"]}
    assert by_name[cp.LINEAR]["mae"] < by_name[cp.BASELINE_MEAN]["mae"]
    assert result["best_mae"] < 250 and result["beats_baseline"] is True
    assert len(result["forecast_values"]) == 7 and min(result["forecast_values"]) >= 0
    assert result["forecast_dates"][0] == result["dates"][-1] + timedelta(days=1)
    for first, second in zip(result["forecast_dates"], result["forecast_dates"][1:]):
        assert second - first == timedelta(days=1)
    assert len(result["feature_table"]) == 11
    assert abs(sum(row["forest_importance"] for row in result["feature_table"]) - 1.0) < 0.05


def test_forecast_follows_the_weekly_pattern():
    result = cp.run_pipeline(synthetic_log(days=60))
    weekend = [
        value
        for day, value in zip(result["forecast_dates"], result["forecast_values"])
        if day.weekday() >= 5
    ]
    weekdays = [
        value
        for day, value in zip(result["forecast_dates"], result["forecast_values"])
        if day.weekday() < 5
    ]
    assert sum(weekend) / len(weekend) > sum(weekdays) / len(weekdays) + 150


def test_pipeline_is_repeatable_and_handles_gaps():
    first = cp.run_pipeline(synthetic_log(days=60))
    second = cp.run_pipeline(synthetic_log(days=60))
    assert (
        first["forecast_values"] == second["forecast_values"]
        and first["comparison"] == second["comparison"]
    )
    gappy = cp.run_pipeline(synthetic_log(days=45, gap_every=5))
    assert gappy["status"] == "ok" and gappy["info"]["used_days"] == 36


def test_pipeline_reports_whether_the_model_beats_the_baseline_even_for_noise():
    noise_only = []
    generator = np.random.default_rng(1)
    for number in range(45):
        noise_only.append(
            entry(
                number + 1,
                date(2026, 9, 1) + timedelta(days=number),
                round(2000 + float(generator.normal(0, 150)), 1),
            )
        )
    result = cp.run_pipeline(analytics.log_to_dataframe(noise_only))
    assert result["status"] == "ok" and isinstance(result["beats_baseline"], bool)
    assert result["beats_baseline"] == (result["best_mae"] < result["baseline_mae"])
