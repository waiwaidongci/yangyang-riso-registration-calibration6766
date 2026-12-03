"""Arrange adjustable jobs by print deadline and group the resulting press work."""

from collections import Counter


def plan(records, capacity: int) -> dict:
    automatic = sorted(
        (row for row in records if not row["review"]),
        key=lambda row: (row["print_deadline_hours"], -row["predicted_offset_mm"], row["id"]),
    )
    items = automatic[:capacity]
    return {
        "capacity_unit": "second_color_setups", "items": items,
        "setups_by_press": dict(sorted(Counter(row["press"] for row in items).items())),
        "deferred_setup_ids": [row["id"] for row in automatic[capacity:]],
        "registration_target_ids": sorted(row["id"] for row in records if row["review"]),
    }
