from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import json
import re
from zoneinfo import ZoneInfo

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from emissions.engine import calculate_footprint
from emissions.exceptions import CalculationInputError
from emissions.factor_registry import FactorRegistry
from emissions.schemas import ALLOWED_CATEGORIES
from extensions import db
from models import ActivityRecord, FootprintEstimate, utc_now


IDEMPOTENCY_KEY = re.compile(r"^[A-Za-z0-9._:-]{8,128}$")
REPORTING_TIMEZONE = "Asia/Kolkata"


class IdempotencyConflict(Exception):
    pass


def _json_dumps(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _request_hash(payload):
    try:
        canonical_request = _json_dumps(payload)
    except (TypeError, ValueError) as error:
        raise CalculationInputError("The request contains invalid JSON values.") from error
    return hashlib.sha256(canonical_request.encode("utf-8")).hexdigest()


def _validate_mode(payload, expected_mode, exactly_one=False):
    if not isinstance(payload, dict) or payload.get("mode") != expected_mode:
        raise CalculationInputError(f"mode must be {expected_mode}.")
    if exactly_one and (
        not isinstance(payload.get("activities"), list)
        or len(payload["activities"]) != 1
    ):
        raise CalculationInputError(
            "Exactly one activity is required for this endpoint."
        )


def _factor_source(line):
    if line.factor_id is None:
        return {}
    return {
        "source_url": line.source_url,
        "download_url": line.source_download_url,
        "publisher": line.source_publisher,
        "publication_year": line.source_year,
        "document": line.source_document,
        "location": line.source_location,
        "source_value": (
            str(line.source_value) if line.source_value is not None else None
        ),
        "source_unit": line.source_unit,
        "source_conversion": line.source_conversion,
        "emissions_basis": line.emissions_basis,
        "gas_components_kg_co2e_per_unit": {
            gas: str(value) for gas, value in line.components.items()
        },
    }


def _precise_result(result):
    return {
        "mode": result.mode,
        "target_country": result.target_country,
        "total_kg_co2e": str(result.total_kg_co2e),
        "category_totals_kg_co2e": {
            category: str(value)
            for category, value in result.category_totals_kg_co2e.items()
        },
        "activities": [
            {
                "entry_id": line.entry_id,
                "category": line.category,
                "activity_type": line.activity_type,
                "amount": str(line.amount),
                "unit": line.activity_unit,
                "activity_date": (
                    line.activity_date.isoformat()
                    if line.activity_date is not None
                    else None
                ),
                "frequency": line.frequency,
                "annualization_factor": str(line.annualization_factor),
                "emissions_kg_co2e": str(line.emissions_kg_co2e),
                "is_international_proxy": line.is_proxy,
                "factor": (
                    {
                        "factor_id": line.factor_id,
                        "factor_value": str(line.factor_value),
                        "factor_unit": line.factor_unit,
                        "factor_version": line.factor_version,
                        "emissions_basis": line.emissions_basis,
                        "gas_coverage": line.gas_coverage,
                        "calculation_boundary": line.boundary,
                        "source_url": line.source_url,
                        "source_download_url": line.source_download_url,
                        "source_publisher": line.source_publisher,
                        "source_year": line.source_year,
                        "source_document": line.source_document,
                        "source_location": line.source_location,
                        "source_value": (
                            str(line.source_value)
                            if line.source_value is not None
                            else None
                        ),
                        "source_unit": line.source_unit,
                        "source_conversion": line.source_conversion,
                        "geographic_applicability": line.geography,
                        "methodology": line.methodology,
                        "components_kg_co2e_per_unit": {
                            gas: str(value)
                            for gas, value in line.components.items()
                        },
                    }
                    if line.factor_id
                    else None
                ),
            }
            for line in result.lines
        ],
    }


def _activity_values(result, payload):
    line = result.lines[0]
    return {
        "category": line.category,
        "activity_type": line.activity_type,
        "input_quantity": line.amount,
        "input_unit": line.activity_unit,
        "activity_date": line.activity_date,
        "emissions_kg_co2e": line.emissions_kg_co2e,
        "gas_coverage": line.gas_coverage,
        "calculation_boundary": (
            line.boundary or "No factor applied because activity quantity is zero."
        ),
        "emissions_basis": line.emissions_basis,
        "emission_factor_id": line.factor_id,
        "factor_value": line.factor_value,
        "factor_unit": line.factor_unit,
        "factor_version": line.factor_version,
        "source_provenance": _json_dumps(_factor_source(line)),
        "calculation_provenance": _json_dumps({
            "engine": "EcoTrack emissions engine v2",
            "request": payload,
            "result": _precise_result(result),
        }),
        "is_international_proxy": line.is_proxy,
        "geographic_applicability": line.geography,
        "target_country": result.target_country,
    }


def validate_idempotency_key(key):
    if not isinstance(key, str) or not IDEMPOTENCY_KEY.fullmatch(key):
        raise CalculationInputError(
            "Idempotency-Key must contain 8 to 128 letters, digits, dots, underscores, colons, or hyphens."
        )
    return key


def create_activity(user_id, payload, idempotency_key):
    _validate_mode(payload, "activity", exactly_one=True)
    key = validate_idempotency_key(idempotency_key)
    payload_hash = _request_hash(payload)

    existing = ActivityRecord.query.filter_by(
        user_id=user_id,
        idempotency_key=key,
    ).first()
    if existing:
        if existing.request_hash != payload_hash:
            raise IdempotencyConflict(
                "This Idempotency-Key was already used with a different request."
            )
        return existing, True

    result = calculate_footprint(payload)
    record = ActivityRecord(
        user_id=user_id,
        idempotency_key=key,
        request_hash=payload_hash,
        **_activity_values(result, payload),
    )
    db.session.add(record)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        existing = ActivityRecord.query.filter_by(
            user_id=user_id,
            idempotency_key=key,
        ).first()
        if existing:
            if existing.request_hash == payload_hash:
                return existing, True
            raise IdempotencyConflict(
                "This Idempotency-Key was already used with a different request."
            )
        raise
    return record, False


def update_activity(record, payload):
    _validate_mode(payload, "activity", exactly_one=True)
    result = calculate_footprint(payload)
    values = _activity_values(result, payload)
    for field, value in values.items():
        setattr(record, field, value)
    record.updated_at = utc_now()
    db.session.commit()
    return record


def create_estimate(user_id, payload):
    _validate_mode(payload, "annualized_estimate")
    result = calculate_footprint(payload)
    response = result.to_dict()
    proxy_used = any(line.is_proxy for line in result.lines)
    coverage = factor_coverage(result.target_country)
    notices = []
    if proxy_used:
        notices.append(
            "One or more international proxy factors were used; see activity provenance."
        )
    if coverage["unavailable_categories"]:
        notices.append(
            "Verified factors are unavailable for: "
            + ", ".join(coverage["unavailable_categories"])
            + "."
        )
    if response["coverage_notice"]:
        notices.append(response["coverage_notice"])

    record = FootprintEstimate(
        user_id=user_id,
        target_country=result.target_country,
        basis="annualized_estimate",
        total_kg_co2e=result.total_kg_co2e,
        category_totals=_json_dumps({
            category: str(value)
            for category, value in result.category_totals_kg_co2e.items()
        }),
        calculation_provenance=_json_dumps({
            "engine": "EcoTrack emissions engine v2",
            "request": payload,
            "result": _precise_result(result),
            "coverage": coverage,
        }),
        proxy_used=proxy_used,
        coverage_notice=" ".join(notices) or None,
    )
    db.session.add(record)
    db.session.commit()
    return record


def factor_coverage(target_country):
    catalog = FactorRegistry.public_catalog()
    locally_applicable_categories = {
        factor["category"]
        for factor in catalog["factors"]
        if factor["geography"] == target_country
    }
    proxy_categories = {
        factor["category"]
        for factor in catalog["factors"]
        if target_country in factor["proxy_for"]
    }
    available_categories = locally_applicable_categories | proxy_categories
    return {
        "target_country": target_country,
        "available_categories": sorted(available_categories),
        "unavailable_categories": sorted(ALLOWED_CATEGORIES - available_categories),
        "locally_applicable_categories": sorted(locally_applicable_categories),
        "proxy_categories": sorted(proxy_categories),
        "unavailable_factors": [
            item
            for item in catalog["unavailable_factors"]
            if item.get("geography") == target_country
        ],
    }


def get_activity(user_id, activity_id):
    return ActivityRecord.query.filter_by(id=activity_id, user_id=user_id).first()


def list_activities(
    user_id,
    page,
    per_page,
    category=None,
    start_date=None,
    end_date=None,
):
    query = ActivityRecord.query.filter_by(user_id=user_id)
    if category:
        query = query.filter_by(category=category)
    if start_date:
        query = query.filter(ActivityRecord.activity_date >= start_date)
    if end_date:
        query = query.filter(ActivityRecord.activity_date <= end_date)
    total = query.count()
    records = (
        query.order_by(
            ActivityRecord.activity_date.desc(),
            ActivityRecord.created_at.desc(),
            ActivityRecord.id.desc(),
        )
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    return records, total


def list_estimates(user_id, page, per_page):
    query = FootprintEstimate.query.filter_by(user_id=user_id)
    total = query.count()
    records = (
        query.order_by(
            FootprintEstimate.created_at.desc(),
            FootprintEstimate.id.desc(),
        )
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    return records, total


def _period_start(value, granularity):
    if granularity == "day":
        return value
    if granularity == "week":
        return value - timedelta(days=value.weekday())
    if granularity == "month":
        return value.replace(day=1)
    return value.replace(month=1, day=1)


def _sum_period(user_id, start_date, end_date):
    query = ActivityRecord.query.filter(
        ActivityRecord.user_id == user_id,
        ActivityRecord.activity_date >= start_date,
        ActivityRecord.activity_date <= end_date,
    )
    total, count = query.with_entities(
        func.coalesce(func.sum(ActivityRecord.emissions_kg_co2e), 0),
        func.count(ActivityRecord.id),
    ).one()
    return {
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "total_kg_co2e": float(total),
        "activity_count": count,
    }


def get_analytics(user_id, start_date=None, end_date=None, granularity="day"):
    today = datetime.now(timezone.utc).astimezone(ZoneInfo(REPORTING_TIMEZONE)).date()
    week_start = today - timedelta(days=today.weekday())
    period_totals = {
        "daily": _sum_period(user_id, today, today),
        "weekly": _sum_period(user_id, week_start, today),
        "monthly": _sum_period(user_id, today.replace(day=1), today),
        "yearly": _sum_period(user_id, today.replace(month=1, day=1), today),
    }

    history_end = end_date or today
    history_start = start_date or (history_end - timedelta(days=364))
    if history_start > history_end:
        raise CalculationInputError(
            "The analytics start date must be on or before its end date."
        )
    base_query = ActivityRecord.query.filter(
        ActivityRecord.user_id == user_id,
        ActivityRecord.activity_date >= history_start,
        ActivityRecord.activity_date <= history_end,
    )
    rows = (
        base_query.with_entities(
            ActivityRecord.activity_date,
            ActivityRecord.emissions_kg_co2e,
            ActivityRecord.is_international_proxy,
            ActivityRecord.emissions_basis,
        )
        .order_by(ActivityRecord.activity_date.asc())
        .all()
    )

    category_rows = (
        db.session.query(
            ActivityRecord.category,
            func.sum(ActivityRecord.emissions_kg_co2e),
            func.count(ActivityRecord.id),
        )
        .filter(
            ActivityRecord.user_id == user_id,
            ActivityRecord.activity_date >= history_start,
            ActivityRecord.activity_date <= history_end,
        )
        .group_by(ActivityRecord.category)
        .all()
    )
    trends = {}
    proxy_count = 0
    for activity_date, emissions, is_proxy, emissions_basis in rows:
        bucket = _period_start(activity_date, granularity).isoformat()
        entry = trends.setdefault(
            bucket,
            {"period_start": bucket, "total_kg_co2e": Decimal("0"), "activity_count": 0},
        )
        entry["total_kg_co2e"] += emissions
        entry["activity_count"] += 1
        proxy_count += int(is_proxy)

    estimate_count = FootprintEstimate.query.filter_by(user_id=user_id).count()
    latest_estimate = (
        FootprintEstimate.query.filter_by(user_id=user_id)
        .order_by(FootprintEstimate.created_at.desc(), FootprintEstimate.id.desc())
        .first()
    )
    target_countries = {
        country
        for (country,) in db.session.query(ActivityRecord.target_country)
        .filter_by(user_id=user_id)
        .distinct()
        .all()
    }
    target_countries.update(
        country
        for (country,) in db.session.query(FootprintEstimate.target_country)
        .filter_by(user_id=user_id)
        .distinct()
        .all()
    )
    if not target_countries:
        target_countries.add("IN")
    coverage_by_country = {
        country: factor_coverage(country)
        for country in sorted(target_countries)
    }
    preferred_country = (
        latest_estimate.target_country
        if latest_estimate
        else sorted(target_countries)[0]
    )

    return {
        "timezone": REPORTING_TIMEZONE,
        "as_of_date": today.isoformat(),
        "logged_activity_totals": period_totals,
        "history": {
            "start_date": history_start.isoformat(),
            "end_date": history_end.isoformat(),
            "granularity": granularity,
            "category_totals": [
                {
                    "category": category,
                    "total_kg_co2e": float(total or 0),
                    "activity_count": count,
                }
                for category, total, count in category_rows
            ],
            "trends": [
                {
                    **entry,
                    "total_kg_co2e": float(entry["total_kg_co2e"]),
                }
                for entry in trends.values()
            ],
            "activity_count": len(rows),
            "proxy_activity_count": proxy_count,
            "incomplete_gas_coverage_activity_count": sum(
                emissions_basis == "co2_only"
                for _, _, _, emissions_basis in rows
            ),
        },
        "annual_estimates": {
            "count": estimate_count,
            "latest": latest_estimate.to_dict() if latest_estimate else None,
            "included_in_logged_activity_totals": False,
        },
        "coverage": {
            **coverage_by_country[preferred_country],
            "by_target_country": coverage_by_country,
        },
    }
