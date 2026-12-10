from collections import defaultdict
from decimal import Decimal, InvalidOperation
import json

from emissions.engine import get_default_registry
from emissions.exceptions import MissingEmissionFactor
from emissions.schemas import ALLOWED_CATEGORIES
from models import ActivityRecord
from services.activity_tracking_service import factor_coverage


_RECOMMENDATIONS = {
    "transport": {
        "title": "Review your logged transport choices",
        "description": (
            "Your dated transport records show the contribution of the modes "
            "and distances you logged."
        ),
        "suggested_action": (
            "For comparable journeys, consider rail where it is practical. "
            "For car journeys, record a compatible passenger-distance mode "
            "before comparing alternatives."
        ),
    },
    "electricity": {
        "title": "Review metered electricity use",
        "description": (
            "Your dated electricity records show where metered use contributes "
            "to your logged activity emissions."
        ),
        "suggested_action": (
            "Review your electricity readings and identify avoidable use; "
            "continue recording kWh to compare future activity."
        ),
    },
    "lpg": {
        "title": "Review recorded LPG use",
        "description": (
            "Your dated LPG records show the contribution of the fuel amounts "
            "you have logged."
        ),
        "suggested_action": (
            "Check for avoidable LPG use and keep recording fuel quantities. "
            "No compatible verified alternative-use factor is available for "
            "a quantified comparison."
        ),
    },
    "natural_gas": {
        "title": "Review recorded natural-gas use",
        "description": (
            "Your dated natural-gas records show the contribution of the fuel "
            "amounts you have logged."
        ),
        "suggested_action": (
            "Check for avoidable natural-gas use and keep recording meter "
            "readings. No compatible verified alternative-use factor is "
            "available for a quantified comparison."
        ),
    },
    "flight": {
        "title": "Review future flight choices",
        "description": (
            "Your dated flight records identify a category to consider when "
            "planning future travel."
        ),
        "suggested_action": (
            "Where practical, consider whether a future trip can be avoided "
            "or made by another mode. Record comparable route and mode details "
            "before estimating a reduction."
        ),
    },
    "waste": {
        "title": "Prevent avoidable food waste",
        "description": (
            "Your dated organic-food-waste records identify an opportunity to "
            "review purchasing, storage, and preparation."
        ),
        "suggested_action": (
            "Try to prevent avoidable food waste and continue recording its "
            "amount and treatment route. The available waste factors have "
            "different boundaries and explicitly are not suitable for "
            "lifecycle comparisons."
        ),
    },
    "food": {
        "title": "Improve food activity detail",
        "description": (
            "Food activity is present in your records, but the current factor "
            "catalog does not provide verified product-level coverage for "
            "your target country."
        ),
        "suggested_action": (
            "Continue logging product and quantity details; do not infer "
            "food-related savings from the current incomplete factor data."
        ),
    },
}

_SUPPORTED_ALTERNATIVE_FACTOR_IDS = {
    ("transport", "average_local_bus"): "gb_national_rail_2026",
}


def _verified_factor(record, registry):
    try:
        calculation = json.loads(record.calculation_provenance)
        lines = calculation["result"]["activities"]
        if not isinstance(lines, list) or len(lines) != 1:
            return None
        line = lines[0]
        factor_data = line["factor"]
        if not isinstance(factor_data, dict):
            return None
        recorded_factor_value = Decimal(str(factor_data["factor_value"]))
        recorded_amount = Decimal(str(line["amount"]))
    except (InvalidOperation, KeyError, TypeError, ValueError):
        return None

    if (
        not record.emission_factor_id
        or line.get("category") != record.category
        or line.get("activity_type") != record.activity_type
        or line.get("unit") != record.input_unit
        or factor_data.get("factor_id") != record.emission_factor_id
        or factor_data.get("emissions_basis") != record.emissions_basis
        or factor_data.get("factor_version") != record.factor_version
        or factor_data.get("geographic_applicability")
        != record.geographic_applicability
    ):
        return None
    try:
        factor, is_proxy = registry.get(
            factor_id=record.emission_factor_id,
            category=record.category,
            activity_type=record.activity_type,
            activity_unit=record.input_unit,
            target_country=record.target_country,
            allow_international_proxy=record.is_international_proxy,
        )
    except MissingEmissionFactor:
        return None

    if (
        factor.factor_value != recorded_factor_value
        or factor.factor_version != record.factor_version
        or factor.geography != record.geographic_applicability
        or is_proxy != record.is_international_proxy
    ):
        return None
    return factor, is_proxy, line, recorded_amount


def _factor_source(factor, is_proxy, role):
    return {
        "role": role,
        "factor_id": factor.factor_id,
        "factor_value": str(factor.factor_value),
        "factor_unit": factor.factor_unit,
        "factor_version": factor.factor_version,
        "emissions_basis": factor.emissions_basis,
        "gas_coverage": factor.gas_coverage,
        "boundary": factor.boundary,
        "geographic_applicability": factor.geography,
        "is_international_proxy": is_proxy,
        "publisher": factor.source_publisher,
        "publication_year": factor.source_year,
        "source_url": factor.source_url,
        "source_document": factor.source_document,
        "source_sheet": factor.source_sheet,
        "source_location": factor.source_location,
    }


def _compatible_comparison(current, alternative):
    return (
        current.category == alternative.category == "transport"
        and current.activity_unit == alternative.activity_unit == "passenger_km"
        and current.factor_unit == alternative.factor_unit
        and current.emissions_basis == alternative.emissions_basis
        and current.factor_version == alternative.factor_version
        and current.source_publisher == alternative.source_publisher
        and current.source_year == alternative.source_year
        and current.geography == alternative.geography
        and current.gas_coverage == alternative.gas_coverage
        and set(current.components) == set(alternative.components)
        and "excludes well-to-tank" in current.boundary.lower()
        and "excludes well-to-tank" in alternative.boundary.lower()
    )


def _unavailable_reduction(reason):
    return {
        "status": "unavailable",
        "amount_kg_co2e": None,
        "unit": "kg CO2e",
        "basis": None,
        "reason": reason,
        "activity_count_included": 0,
        "activity_count_excluded": 0,
        "assumptions": [],
        "source_metadata": [],
        "proxy_used": False,
    }


def _unavailable_reason(category):
    return {
        "electricity": (
            "The verified catalog has no compatible lower-use scenario factor; "
            "usage records alone do not quantify a reduction."
        ),
        "lpg": (
            "No verified factor is available for a compatible lower-use or "
            "alternative-fuel scenario."
        ),
        "natural_gas": (
            "No verified factor is available for a compatible lower-use or "
            "alternative-fuel scenario."
        ),
        "flight": (
            "The catalog has no route-compatible alternative-mode factor with "
            "a comparable boundary and emissions basis."
        ),
        "waste": (
            "The available waste factors have different system boundaries, "
            "and their source explicitly says they are not suitable for "
            "lifecycle comparisons."
        ),
        "food": (
            "Verified product-level factors for this target country are "
            "unavailable."
        ),
    }.get(
        category,
        "No compatible verified factor comparison is available for this category.",
    )


def _disclosures(category_records, category, verified_factors):
    notices = []
    if any(record.is_international_proxy for record in category_records):
        notices.append(
            "International proxy factors were used; the values are not "
            "country-specific."
        )
    if any(record.emissions_basis == "co2_only" for record in category_records):
        notices.append(
            "One or more records cover CO2 only; their coverage is incomplete "
            "for total CO2e."
        )
    if any(
        verified_factors.get(record.id) is None for record in category_records
    ):
        notices.append(
            "Some recorded factors could not be revalidated against the active "
            "verified factor catalog."
        )
    if category == "waste":
        notices.append(
            "The waste factor source warns that its treatment factors are not "
            "suitable for lifecycle comparisons."
        )
    return notices


def _project_bus_to_rail(records, registry):
    alternative_id = _SUPPORTED_ALTERNATIVE_FACTOR_IDS[
        ("transport", "average_local_bus")
    ]
    projected_reduction = Decimal("0")
    included = 0
    excluded = 0
    proxy_used = False
    sources = {}

    for record in records:
        verified = _verified_factor(record, registry)
        if verified is None:
            excluded += 1
            continue
        current, current_is_proxy, line, amount = verified
        if record.activity_type != "average_local_bus" or amount <= 0:
            excluded += 1
            continue
        try:
            alternative, alternative_is_proxy = registry.get(
                factor_id=alternative_id,
                category="transport",
                activity_type="national_rail",
                activity_unit=record.input_unit,
                target_country=record.target_country,
                allow_international_proxy=record.is_international_proxy,
            )
        except MissingEmissionFactor:
            excluded += 1
            continue

        if (
            not _compatible_comparison(current, alternative)
            or Decimal(str(line["emissions_kg_co2e"]))
            != amount * current.factor_value
        ):
            excluded += 1
            continue

        reduction = amount * (
            current.factor_value - alternative.factor_value
        )
        if reduction <= 0:
            excluded += 1
            continue

        projected_reduction += reduction
        included += 1
        proxy_used = proxy_used or current_is_proxy or alternative_is_proxy
        sources[current.factor_id] = _factor_source(current, current_is_proxy, "observed")
        sources[alternative.factor_id] = _factor_source(
            alternative,
            alternative_is_proxy,
            "projected_alternative",
        )

    if not included:
        return _unavailable_reduction(
            "No positive reduction scenario could be calculated from a logged "
            "local-bus activity and a verified, compatible rail factor."
        )

    return {
        "status": "projected",
        "amount_kg_co2e": float(projected_reduction),
        "unit": "kg CO2e",
        "basis": "Same logged passenger-kilometres; dated activity total, not annualized.",
        "reason": (
            "Scenario comparison only; this is not an observed or achieved "
            "reduction."
        ),
        "activity_count_included": included,
        "activity_count_excluded": excluded,
        "assumptions": [
            "The same passenger-kilometres are travelled by national rail instead of local bus.",
            "Both factors use the same publisher, reporting year, emissions basis, passenger-kilometre unit, and gas-component coverage.",
            "The factors exclude well-to-tank emissions; the comparison does not represent a full lifecycle assessment.",
            "If marked as an international proxy, the projection uses UK factors and is not country-specific.",
        ],
        "source_metadata": list(sources.values()),
        "proxy_used": proxy_used,
    }


def _source_metadata(records, verified_factors):
    sources = {}
    for record in records:
        verified = verified_factors.get(record.id)
        if verified is None:
            continue
        factor, is_proxy, _, _ = verified
        sources[(factor.factor_id, is_proxy)] = _factor_source(
            factor,
            is_proxy,
            "observed",
        )
    return list(sources.values())


def _onboarding_recommendations():
    return [{
        "title": "Start logging dated activities",
        "description": (
            "No dated activity records are available. Annualized estimates "
            "are kept separate and are not used as activity history."
        ),
        "category": "onboarding",
        "priority": "high",
        "priority_rank": 1,
        "reasoning": (
            "Personalized recommendations require dated activity records; "
            "unrecorded categories are unknown, not zero."
        ),
        "suggested_action": (
            "Log a dated activity with its quantity, unit, and category to "
            "begin receiving evidence-based recommendations."
        ),
        "estimated_reduction": _unavailable_reduction(
            "There are no dated activity records from which to calculate a scenario."
        ),
        "actual_achieved_reduction": {
            "status": "not_measured",
            "amount_kg_co2e": None,
            "unit": "kg CO2e",
            "reason": "No post-action activity comparison is available.",
        },
        "source_metadata": [],
        "data": {
            "activity_count": 0,
            "emissions_kg_co2e": 0.0,
            "share_of_logged_emissions_percent": None,
            "proxy_activity_count": 0,
            "incomplete_gas_coverage_activity_count": 0,
            "verified_factor_count": 0,
            "target_countries": [],
        },
    }]


def get_activity_recommendations(user_id):
    """Rank evidence-based suggestions using only this user's dated activities."""
    records = (
        ActivityRecord.query.filter_by(user_id=user_id)
        .order_by(ActivityRecord.id.asc())
        .all()
    )
    if not records:
        return {
            "success": True,
            "basis": "dated_activity",
            "annualized_estimates_included": False,
            "ranking_method": (
                "Descending logged category emissions; compatible projected "
                "reduction and verified data availability break ties."
            ),
            "recommendations": _onboarding_recommendations(),
            "coverage": {
                "recorded_categories": [],
                "unrecorded_categories": sorted(ALLOWED_CATEGORIES),
                "unrecorded_categories_are_zero": False,
                "by_target_country": {},
                "notice": (
                    "No activity target country is available to assess factor "
                    "coverage; unrecorded categories are unknown, not zero."
                ),
            },
        }

    registry = get_default_registry()
    grouped = defaultdict(list)
    totals = defaultdict(Decimal)
    countries = set()
    verified_factors = {}

    for record in records:
        grouped[record.category].append(record)
        totals[record.category] += record.emissions_kg_co2e
        countries.add(record.target_country)
        verified_factors[record.id] = _verified_factor(record, registry)

    reductions = {}
    for category, category_records in grouped.items():
        if category == "transport":
            reductions[category] = _project_bus_to_rail(category_records, registry)
        else:
            reductions[category] = _unavailable_reduction(
                _unavailable_reason(category)
            )

    total_emissions = sum(totals.values(), Decimal("0"))
    verified_counts = {
        category: sum(
            verified_factors.get(record.id) is not None
            for record in category_records
        )
        for category, category_records in grouped.items()
    }

    ordered_categories = sorted(
        grouped,
        key=lambda category: (
            -totals[category],
            -Decimal(str(reductions[category]["amount_kg_co2e"] or 0)),
            -verified_counts[category],
            category,
        ),
    )
    recommendations = []
    for rank, category in enumerate(ordered_categories, start=1):
        category_records = grouped[category]
        category_total = totals[category]
        share = (
            float(category_total / total_emissions * Decimal("100"))
            if total_emissions > 0
            else None
        )
        template = _RECOMMENDATIONS.get(category, {
            "title": "Review this activity category",
            "description": "Your dated records include this activity category.",
            "suggested_action": (
                "Continue recording the activity and review its factor "
                "coverage before estimating changes."
            ),
        })
        if share is None:
            contribution = (
                f"{len(category_records)} dated record(s) were logged, but "
                "their recorded emissions total is zero."
            )
        else:
            contribution = (
                f"{category_total:.2f} kg CO2e across {len(category_records)} "
                f"dated record(s), {share:.1f}% of logged activity emissions."
            )

        recommendation = {
            "title": template["title"],
            "description": template["description"],
            "category": category,
            "priority": "high" if rank == 1 else "medium" if rank <= 3 else "low",
            "priority_rank": rank,
            "reasoning": contribution,
            "suggested_action": template["suggested_action"],
            "estimated_reduction": reductions[category],
            "disclosures": _disclosures(
                category_records,
                category,
                verified_factors,
            ),
            "actual_achieved_reduction": {
                "status": "not_measured",
                "amount_kg_co2e": None,
                "unit": "kg CO2e",
                "reason": "No post-action activity comparison is available.",
            },
            "source_metadata": _source_metadata(
                category_records,
                verified_factors,
            ),
            "data": {
                "activity_count": len(category_records),
                "emissions_kg_co2e": float(category_total),
                "share_of_logged_emissions_percent": share,
                "proxy_activity_count": sum(
                    record.is_international_proxy for record in category_records
                ),
                "incomplete_gas_coverage_activity_count": sum(
                    record.emissions_basis == "co2_only"
                    for record in category_records
                ),
                "verified_factor_count": verified_counts[category],
                "target_countries": sorted({
                    record.target_country for record in category_records
                }),
            },
        }
        recommendations.append(recommendation)

    coverage_by_country = {
        country: factor_coverage(country)
        for country in sorted(countries)
    }
    return {
        "success": True,
        "basis": "dated_activity",
        "annualized_estimates_included": False,
        "ranking_method": (
            "Descending logged category emissions; compatible projected "
            "reduction and verified data availability break ties."
        ),
        "recommendations": recommendations,
        "coverage": {
            "recorded_categories": sorted(grouped),
            "unrecorded_categories": sorted(ALLOWED_CATEGORIES - set(grouped)),
            "unrecorded_categories_are_zero": False,
            "by_target_country": coverage_by_country,
            "notice": (
                "Unrecorded categories and unavailable factor coverage do not "
                "imply zero emissions."
            ),
        },
    }
