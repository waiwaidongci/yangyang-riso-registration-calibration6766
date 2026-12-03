"""Synthetic paired registration marks and pending second-color jobs."""

import numpy as np


def sample_rows():
    rng = np.random.default_rng(1342)
    rows = []
    for i in range(180):
        width = round(float(rng.uniform(160, 320)), 1)
        moisture = round(float(rng.uniform(4, 12)), 2)
        curl = round(float(rng.uniform(-4, 4)), 2)
        speed = round(float(rng.uniform(54, 110)), 1)
        room = round(float(rng.uniform(17, 29)), 1)
        x = 0.011 * (width - 220) + 0.13 * curl - 0.008 * (speed - 80) + rng.normal(0, .075)
        y = 0.125 * (moisture - 7) - 0.085 * curl + 0.015 * (room - 23) + rng.normal(0, .075)
        observed = i < 150
        if i in (154, 177):
            width = 361.0
        rows.append({
            "id": f"register-{i + 1:03d}", "press": ("east-mz", "west-mf")[i % 2],
            "paper": ("recycled-135", "smooth-110", "rough-150")[i % 3],
            "stock_width_mm": width, "moisture_pct": moisture, "curl_mm": curl,
            "feed_speed_ppm": speed, "temperature_c": room, "print_deadline_hours": float(rng.integers(1, 45)),
            "shift_x_mm": round(float(x), 3) if observed else 0.0,
            "shift_y_mm": round(float(y), 3) if observed else 0.0,
            "observed": int(observed),
        })
    return rows
