from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
import re

from emissions.exceptions import CalculationInputError


MAX_ACTIVITY_AMOUNT = Decimal("1000000000")
ALLOWED_MODES = {"activity", "annualized_estimate"}
ALLOWED_FREQUENCIES = {"day", "week", "month", "year"}
ALLOWED_CATEGORIES = {
    "transport",
    "electricity",
    "lpg",
    "natural_gas",
    "flight",
    "food",
    "waste",
}
ALLOWED_ACTIVITY_TYPES = {
    "transport": {
        "average_petrol_car",
        "average_local_bus",
        "national_rail",
    },
    "electricity": {"grid_electricity"},
    "lpg": {"lpg_combustion"},
    "natural_gas": {"natural_gas_combustion"},
    "flight": {"international_non_uk_economy"},
    "food": {"food_product_mass"},
    "waste": {"organic_food_waste"},
}
ACTIVITY_UNITS = {
    "average_petrol_car": "vehicle_km",
    "average_local_bus": "passenger_km",
    "national_rail": "passenger_km",
    "grid_electricity": "kWh",
    "lpg_combustion": "kg",
    "natural_gas_combustion": "m3",
    "international_non_uk_economy": "passenger_km",
    "food_product_mass": "kg",
    "organic_food_waste": "kg",
}
COUNTRY_CODE = re.compile(r"^[A-Z]{2}$")
ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


@dataclass(frozen=True)
class ActivityInput:
    entry_id: str
    category: str
    activity_type: str
    amount: Decimal
    unit: str
    factor_id: str | None
    activity_date: date | None
    frequency: str | None
    occupants: int
    origin_country: str | None
    destination_country: str | None
    aviation_effects: str | None


@dataclass(frozen=True)
class CalculationRequest:
    mode: str
    target_country: str
    allow_international_proxy: bool
    activities: tuple[ActivityInput, ...]


def _decimal_amount(value, field_name):
    if isinstance(value, bool) or not isinstance(value, (int, float, str, Decimal)):
        raise CalculationInputError(f"{field_name} must be a finite non-negative number.")
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise CalculationInputError(
            f"{field_name} must be a finite non-negative number."
        )
    if not amount.is_finite() or amount < 0 or amount > MAX_ACTIVITY_AMOUNT:
        raise CalculationInputError(
            f"{field_name} must be finite, non-negative, and within supported limits."
        )
    return amount


def parse_calculation_request(data):
    if not isinstance(data, dict):
        raise CalculationInputError("A JSON object is required.")

    allowed_request_fields = {
        "mode",
        "target_country",
        "allow_international_proxy",
        "activities",
    }
    if set(data) - allowed_request_fields:
        raise CalculationInputError("The request contains unsupported fields.")

    mode = data.get("mode")
    if not isinstance(mode, str) or mode not in ALLOWED_MODES:
        raise CalculationInputError(
            "mode must be activity or annualized_estimate."
        )

    target_country = data.get("target_country", "IN")
    if not isinstance(target_country, str) or not COUNTRY_CODE.fullmatch(target_country):
        raise CalculationInputError("target_country must be an uppercase ISO country code.")

    allow_proxy = data.get("allow_international_proxy", False)
    if not isinstance(allow_proxy, bool):
        raise CalculationInputError("allow_international_proxy must be a boolean.")

    raw_activities = data.get("activities")
    if not isinstance(raw_activities, list) or not 1 <= len(raw_activities) <= 100:
        raise CalculationInputError("activities must contain between 1 and 100 entries.")

    activities = []
    entry_ids = set()
    common_fields = {
        "entry_id",
        "category",
        "activity_type",
        "amount",
        "unit",
        "factor_id",
        "frequency",
        "activity_date",
        "occupants",
        "origin_country",
        "destination_country",
        "aviation_effects",
    }

    for index, raw in enumerate(raw_activities):
        if not isinstance(raw, dict):
            raise CalculationInputError(f"activities[{index}] must be an object.")
        if set(raw) - common_fields:
            raise CalculationInputError(
                f"activities[{index}] contains unsupported fields."
            )

        entry_id = raw.get("entry_id")
        if not isinstance(entry_id, str) or not entry_id.strip() or len(entry_id) > 100:
            raise CalculationInputError(
                f"activities[{index}].entry_id must be a non-empty string of at most 100 characters."
            )
        if entry_id in entry_ids:
            raise CalculationInputError("entry_id values must be unique within a request.")
        entry_ids.add(entry_id)

        category = raw.get("category")
        activity_type = raw.get("activity_type")
        if not isinstance(category, str) or category not in ALLOWED_CATEGORIES:
            raise CalculationInputError(f"activities[{index}].category is not supported.")
        if (
            not isinstance(activity_type, str)
            or activity_type not in ALLOWED_ACTIVITY_TYPES[category]
        ):
            raise CalculationInputError(
                f"activities[{index}].activity_type is not supported for {category}."
            )

        amount = _decimal_amount(raw.get("amount"), f"activities[{index}].amount")
        unit = raw.get("unit")
        if not isinstance(unit, str) or not unit.strip():
            raise CalculationInputError(f"activities[{index}].unit is required.")
        expected_unit = ACTIVITY_UNITS[activity_type]
        if unit != expected_unit:
            raise CalculationInputError(
                f"activities[{index}].unit must be {expected_unit} for {activity_type}."
            )

        factor_id = raw.get("factor_id")
        if factor_id is not None and (
            not isinstance(factor_id, str) or not factor_id.strip()
        ):
            raise CalculationInputError(
                f"activities[{index}].factor_id must be a non-empty string."
            )

        frequency = raw.get("frequency")
        activity_date = raw.get("activity_date")
        if mode == "activity":
            if frequency is not None:
                raise CalculationInputError(
                    "frequency is valid only for annualized_estimate mode."
                )
            if not isinstance(activity_date, str):
                raise CalculationInputError(
                    f"activities[{index}].activity_date is required for activity mode."
                )
            if not ISO_DATE.fullmatch(activity_date):
                raise CalculationInputError(
                    f"activities[{index}].activity_date must use YYYY-MM-DD."
                )
            try:
                activity_date = date.fromisoformat(activity_date)
            except ValueError:
                raise CalculationInputError(
                    f"activities[{index}].activity_date must use YYYY-MM-DD."
                )
        else:
            if activity_date is not None:
                raise CalculationInputError(
                    "activity_date is valid only for activity mode."
                )
            if (
                not isinstance(frequency, str)
                or frequency not in ALLOWED_FREQUENCIES
            ):
                raise CalculationInputError(
                    f"activities[{index}].frequency must be day, week, month, or year."
                )

        occupants = raw.get("occupants", 1)
        if isinstance(occupants, bool) or not isinstance(occupants, int):
            raise CalculationInputError(
                f"activities[{index}].occupants must be an integer."
            )
        if not 1 <= occupants <= 100:
            raise CalculationInputError(
                f"activities[{index}].occupants must be between 1 and 100."
            )

        origin_country = raw.get("origin_country")
        destination_country = raw.get("destination_country")
        aviation_effects = raw.get("aviation_effects")
        if category == "flight":
            for name, value in (
                ("origin_country", origin_country),
                ("destination_country", destination_country),
            ):
                if not isinstance(value, str) or not COUNTRY_CODE.fullmatch(value):
                    raise CalculationInputError(
                        f"activities[{index}].{name} must be an uppercase ISO country code."
                    )
            if origin_country == destination_country:
                raise CalculationInputError(
                    "The available flight proxy does not cover domestic flights."
                )
            if (
                not isinstance(aviation_effects, str)
                or aviation_effects not in {"direct_only", "with_radiative_forcing"}
            ):
                raise CalculationInputError(
                    "Flight activities must explicitly select aviation_effects."
                )
        elif any(value is not None for value in (
            origin_country, destination_country, aviation_effects
        )):
            raise CalculationInputError(
                "Flight-specific fields are valid only for flight activities."
            )

        if activity_type != "average_petrol_car" and "occupants" in raw:
            raise CalculationInputError(
                "occupants is valid only for private-car activities."
            )

        activities.append(ActivityInput(
            entry_id=entry_id,
            category=category,
            activity_type=activity_type,
            amount=amount,
            unit=unit,
            factor_id=factor_id,
            activity_date=activity_date,
            frequency=frequency,
            occupants=occupants,
            origin_country=origin_country,
            destination_country=destination_country,
            aviation_effects=aviation_effects,
        ))

    return CalculationRequest(
        mode=mode,
        target_country=target_country,
        allow_international_proxy=allow_proxy,
        activities=tuple(activities),
    )
