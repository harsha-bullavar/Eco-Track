"""Compatibility recommendations for the legacy annualized-footprint API."""

from decimal import Decimal, InvalidOperation


TIPS_DATABASE = {
    "focus_travel": [
        "For a comparable journey, consider public transit or rail where practical.",
        "Log the distance and travel mode for future comparisons.",
    ],
    "focus_energy": [
        "Review your electricity use and identify consumption you can avoid.",
        "Continue recording metered electricity use to track changes over time.",
    ],
    "focus_food": [
        "Plan purchases and meals to avoid food that would otherwise go uneaten.",
        "Record food and waste details to improve the coverage of future estimates.",
    ],
    "general": [
        "Continue recording activities so future recommendations can use your data.",
    ],
}


def get_personalized_recommendations(footprint_data):
    """Return legacy string tips focused on the largest valid supplied category."""
    if not isinstance(footprint_data, dict):
        return TIPS_DATABASE["general"][:]

    fields = (
        ("travel", "focus_travel"),
        ("energy", "focus_energy"),
        ("food", "focus_food"),
    )
    values = []
    for category, focus in fields:
        value = footprint_data.get(category)
        if isinstance(value, bool):
            continue
        try:
            amount = Decimal(str(value))
        except (InvalidOperation, ValueError):
            continue
        if amount.is_finite() and amount >= 0:
            values.append((amount, focus))

    if not values:
        return TIPS_DATABASE["general"][:]

    _, focus = max(values, key=lambda item: item[0])
    return TIPS_DATABASE[focus][:2] + TIPS_DATABASE["general"][:]
