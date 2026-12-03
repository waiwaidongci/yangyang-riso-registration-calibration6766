"""Estimate both axes of the second-pass registration offset."""

import numpy as np
from sklearn.linear_model import Ridge
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

from src.domain.numeric import matrix, number


INPUTS = ("stock_width_mm", "moisture_pct", "curl_mm", "feed_speed_ppm", "temperature_c")
TARGETS = ("shift_x_mm", "shift_y_mm")
SEED = 6023
MAX_CORRECTION_MM = 2.0
ADJUSTMENT_MM = 0.05


def estimate(fit_rows, candidates, alpha):
    measurements = matrix(fit_rows, INPUTS)
    scaler = StandardScaler().fit(measurements)
    model = Ridge(alpha=alpha, solver="svd")
    model.fit(scaler.transform(measurements), matrix(fit_rows, TARGETS))
    return model.predict(scaler.transform(matrix(candidates, INPUTS)))


def evaluate(rows, params):
    ordered = sorted(rows, key=lambda row: row["id"])
    history = [row for row in ordered if row["observed"]]
    unprinted = [row for row in ordered if not row["observed"]]
    if len(history) < 32:
        raise ValueError("Provide at least 32 measured two-color test sheets.")
    if any(row["shift_x_mm"] or row["shift_y_mm"] for row in unprinted):
        raise ValueError("Unprinted sheets must use zero for both measured offsets.")
    train, test = train_test_split(history, test_size=.25, random_state=SEED)
    holdout = estimate(train, test, params.ridge_alpha)
    measured = matrix(test, TARGETS)
    error = measured - holdout
    center = np.mean(matrix(train, TARGETS), axis=0)
    fit_rows = history if unprinted else train
    candidates = unprinted or test
    prediction = estimate(fit_rows, candidates, params.ridge_alpha) if unprinted else holdout
    features = matrix(fit_rows, INPUTS)
    low, high = features.min(axis=0), features.max(axis=0)
    supported_combinations = {(row["press"], row["paper"]) for row in fit_rows}
    records = []
    for row, predicted, observation in zip(candidates, prediction, matrix(candidates, INPUTS)):
        outside = bool(np.any((observation < low) | (observation > high)))
        unsupported = (row["press"], row["paper"]) not in supported_combinations
        beyond_adjustment = bool(np.any(np.abs(predicted) > MAX_CORRECTION_MM))
        correction = -ADJUSTMENT_MM * np.rint(predicted / ADJUSTMENT_MM)
        manual = outside or beyond_adjustment or unsupported
        records.append({
            "id": row["id"], "press": row["press"], "paper": row["paper"],
            "print_deadline_hours": row["print_deadline_hours"],
            "predicted_offset_mm": number(np.linalg.norm(predicted)),
            "second_pass_x_offset_mm": number(predicted[0]), "second_pass_y_offset_mm": number(predicted[1]),
            "planned_x_adjustment_mm": None if manual else number(correction[0]),
            "planned_y_adjustment_mm": None if manual else number(correction[1]),
            "review": manual,
        })
    return {
        "metrics": {"holdout_registration_radial_mae_mm": number(np.mean(np.linalg.norm(error, axis=1))),
                    "holdout_constant_radial_mae_mm": number(np.mean(np.linalg.norm(measured - center, axis=1))),
                    "holdout_horizontal_mae_mm": number(np.mean(np.abs(error[:, 0]))),
                    "holdout_vertical_mae_mm": number(np.mean(np.abs(error[:, 1])))},
        "diagnostics": {"held_out_sheets": len(test), "correction_step_mm": ADJUSTMENT_MM,
                        "max_automatic_axis_adjustment_mm": MAX_CORRECTION_MM,
                        "release_source": "queued" if unprinted else "held-out-replay"},
        "records": records,
    }
