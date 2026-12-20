"""Compare regressors on a chronological split and forecast logged intake."""

from datetime import timedelta

import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression

from ml import feature_engineering as fe
from ml import model_evaluation as ev

MIN_LOGGED_DAYS = 28
FORECAST_DAYS = 7
RANDOM_SEED = 42
LINEAR = "Linear Regression"
FOREST = "Random Forest"
BASELINE_PREVIOUS = "Baseline: same as previous logged day"
BASELINE_MEAN = "Baseline: average of training days"


def make_models():
    """New, untrained models (a fixed random seed makes the Random Forest give the same result every time)."""
    return {
        LINEAR: LinearRegression(),
        FOREST: RandomForestRegressor(
            n_estimators=200, max_depth=4, min_samples_leaf=2, random_state=RANDOM_SEED
        ),
    }


def forecast_future(model, dates, values, horizon=FORECAST_DAYS):
    """
    Predict the next `horizon` days one after another. Each prediction is added to the history so the next day can use it
    (so errors can build up: the further ahead, the less reliable). Returns (forecast_dates, forecast_values).
    """
    history_dates = list(dates)
    history_values = list(values)
    forecast_dates = []
    forecast_values = []
    for step in range(1, horizon + 1):
        target_date = dates[-1] + timedelta(days=step)
        features = np.array(
            [fe.build_feature_row(history_dates, history_values, target_date)], dtype=float
        )
        prediction = max(0.0, float(model.predict(features)[0]))
        forecast_dates.append(target_date)
        forecast_values.append(prediction)
        history_dates.append(target_date)
        history_values.append(prediction)
    return forecast_dates, forecast_values


def feature_explanations(models):
    """Which inputs matter? Coefficients for Linear Regression, importances for Random Forest."""
    rows = []
    for position in range(len(fe.FEATURE_NAMES)):
        name = fe.FEATURE_NAMES[position]
        rows.append(
            {
                "feature": fe.FEATURE_LABELS[name],
                "linear_coefficient": round(float(models[LINEAR].coef_[position]), 3),
                "forest_importance": round(float(models[FOREST].feature_importances_[position]), 3),
            }
        )
    return rows


def run_pipeline(df, include_demo=False, horizon=FORECAST_DAYS, as_of=None):
    """
    Train, evaluate and forecast. `df` is the food log DataFrame.
    Returns a dictionary. result["status"] is "ok" or "insufficient_data"; result["info"] describes the data used.
    """
    if as_of is not None and not df.empty:
        df = df[df["date"].dt.date <= as_of]
    dates, values, info = fe.daily_calorie_series(df, include_demo)
    result = {"status": "insufficient_data", "info": info, "minimum_days": MIN_LOGGED_DAYS}
    if len(values) < MIN_LOGGED_DAYS:
        needed = MIN_LOGGED_DAYS - len(values)
        result["message"] = (
            "You have "
            + str(len(values))
            + " logged day(s) of real data. NutriTrack needs at least "
            + str(MIN_LOGGED_DAYS)
            + " to train and test a model honestly: "
            + str(needed)
            + " more day(s)."
        )
        return result

    table = fe.build_training_table(dates, values)
    train_rows, test_rows = ev.split_sizes(len(table["y"]))
    X_train, y_train = table["X"][:train_rows], table["y"][:train_rows]
    X_test, y_test = table["X"][train_rows:], table["y"][train_rows:]
    test_dates = table["dates"][train_rows:]

    predictions = {
        BASELINE_PREVIOUS: X_test[:, fe.FEATURE_NAMES.index("prev_1")],
        BASELINE_MEAN: np.full(len(y_test), float(np.mean(y_train))),
    }
    models = make_models()
    for name in models:
        models[name].fit(X_train, y_train)
        predictions[name] = models[name].predict(X_test)

    comparison = []
    for name in predictions:
        metrics = ev.error_metrics(y_test, predictions[name])
        comparison.append(
            {
                "model": name,
                "kind": "model" if name in models else "baseline",
                "mae": metrics["mae"],
                "rmse": metrics["rmse"],
                "r2": metrics["r2"],
            }
        )

    model_rows = [row for row in comparison if row["kind"] == "model"]
    baseline_rows = [row for row in comparison if row["kind"] == "baseline"]
    best = min(model_rows, key=lambda row: (row["mae"], row["rmse"]))
    best_baseline_mae = min(row["mae"] for row in baseline_rows)

    explanation_models = make_models()
    for name in explanation_models:
        explanation_models[name].fit(table["X"], table["y"])

    final_model = explanation_models[best["model"]]
    forecast_dates, forecast_values = forecast_future(final_model, dates, values, horizon)
    result.update(
        {
            "status": "ok",
            "dates": dates,
            "values": values,
            "train_rows": train_rows,
            "test_rows": test_rows,
            "train_end": table["dates"][train_rows - 1],
            "test_dates": test_dates,
            "test_actual": [float(v) for v in y_test],
            "test_predictions": {name: [float(v) for v in predictions[name]] for name in predictions},
            "comparison": comparison,
            "best_model": best["model"],
            "best_mae": best["mae"],
            "best_rmse": best["rmse"],
            "baseline_mae": best_baseline_mae,
            "beats_baseline": best["mae"] < best_baseline_mae,
            "forecast_dates": forecast_dates,
            "forecast_values": forecast_values,
            "feature_table": feature_explanations(explanation_models),
        }
    )
    return result
