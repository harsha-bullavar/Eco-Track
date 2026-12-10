import math


NUMERIC_DEFAULTS = {
    "car_km": 0,
    "flight_hours": 0,
    "public_transit_km": 0,
    "electricity_kwh": 0,
    "natural_gas": 0,
}
MAX_INPUT_VALUE = 1_000_000_000
CAR_TYPES = {"gasoline", "electric"}
DIET_TYPES = {"meat_lover", "average", "vegetarian", "vegan"}


def validate_footprint_payload(data):
    if not isinstance(data, dict):
        raise ValueError("A JSON object is required.")

    normalized = {}
    for field, default in NUMERIC_DEFAULTS.items():
        value = data.get(field, default)
        if isinstance(value, bool) or not isinstance(value, (int, float, str)):
            raise ValueError(f"{field} must be a finite non-negative number.")
        if isinstance(value, str) and not value.strip():
            raise ValueError(f"{field} must be a finite non-negative number.")
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError):
            raise ValueError(f"{field} must be a finite non-negative number.")
        if (
            not math.isfinite(number)
            or number < 0
            or number > MAX_INPUT_VALUE
        ):
            raise ValueError(
                f"{field} must be finite, non-negative, and within supported limits."
            )
        normalized[field] = number

    car_type = data.get("car_type", "gasoline")
    if not isinstance(car_type, str) or car_type not in CAR_TYPES:
        raise ValueError("car_type must be gasoline or electric.")

    diet_type = data.get("diet_type", "average")
    if not isinstance(diet_type, str) or diet_type not in DIET_TYPES:
        raise ValueError("diet_type is not supported.")

    normalized["car_type"] = car_type
    normalized["diet_type"] = diet_type
    return normalized
