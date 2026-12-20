"""Evaluate forecasts against baseline predictors."""

import numpy as np

TEST_FRACTION = 0.2
MIN_TEST_ROWS = 5


def split_sizes(row_count, test_fraction=TEST_FRACTION, min_test_rows=MIN_TEST_ROWS):
    """Returns (train_rows, test_rows). The LAST rows are used for testing."""
    test_rows = max(min_test_rows, int(round(row_count * test_fraction)))
    return row_count - test_rows, test_rows


def error_metrics(y_true, y_pred):
    """
    MAE  = average size of the error (in kcal).
    RMSE = like MAE but big mistakes count more (in kcal).
    R2   = share of the day-to-day variation the model explains (1 = perfect, 0 = no better than the average,
           negative = worse than the average). It is None when it cannot be calculated.
    """
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    errors = y_true - y_pred
    mae = float(np.mean(np.abs(errors)))
    rmse = float(np.sqrt(np.mean(errors**2)))
    r2 = None
    total_variation = float(np.sum((y_true - np.mean(y_true)) ** 2))
    if len(y_true) >= 2 and total_variation > 0:
        r2 = 1 - float(np.sum(errors**2)) / total_variation
    return {"mae": mae, "rmse": rmse, "r2": r2}
