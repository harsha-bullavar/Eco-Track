import json
import os
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import func

from extensions import db
from models import ActivityRecord
from services.activity_tracking_service import (
    REPORTING_TIMEZONE,
    get_analytics,
)
from services.chatbot_intents import recognize_intent
from services.recommendation_service import get_activity_recommendations


KB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    "chat_kb.json",
)


def _load_knowledge_base():
    try:
        with open(KB_PATH, "r", encoding="utf-8") as knowledge_file:
            knowledge_base = json.load(knowledge_file)
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError("The Eco Assistant knowledge base could not be loaded.") from error
    if not isinstance(knowledge_base, dict) or not all(
        isinstance(entry, dict)
        and isinstance(entry.get("answer"), str)
        and isinstance(entry.get("sources"), list)
        for entry in knowledge_base.values()
    ):
        raise RuntimeError("The Eco Assistant knowledge base has an invalid structure.")
    return knowledge_base


LOCAL_KB = _load_knowledge_base()
_PERIOD_NAMES = {
    "day": "daily",
    "week": "weekly",
    "month": "monthly",
    "year": "yearly",
}
_PERIOD_KEYS = {
    "day": "daily",
    "week": "weekly",
    "month": "monthly",
    "year": "yearly",
}
_VALID_GRANULARITIES = set(_PERIOD_NAMES)
_VALID_CONTEXT_INTENTS = {
    "activity_summary",
    "recommendations",
}


def _knowledge_answer(key):
    entry = LOCAL_KB[key]
    return entry["answer"], entry["sources"]


def _guidance_key(category):
    if category == "transport":
        return "transport_guidance"
    if category == "electricity":
        return "electricity_guidance"
    if category in {"lpg", "natural_gas"}:
        return "fuel_guidance"
    if category == "flight":
        return "flight_guidance"
    if category == "waste":
        return "waste_guidance"
    if category == "food":
        return "food_guidance"
    return "general_guidance"


def _period_window(granularity):
    today = (
        datetime.now(timezone.utc)
        .astimezone(ZoneInfo(REPORTING_TIMEZONE))
        .date()
    )
    if granularity == "day":
        return today, today
    if granularity == "week":
        return today - timedelta(days=today.weekday()), today
    if granularity == "month":
        return today.replace(day=1), today
    return today.replace(month=1, day=1), today


def _source_metadata_for_categories(user_id, categories=None):
    recommendation_data = get_activity_recommendations(user_id)
    sources = {}
    for recommendation in recommendation_data["recommendations"]:
        if (
            categories is not None
            and recommendation["category"] not in categories
        ):
            continue
        for source in recommendation["source_metadata"]:
            key = (
                source.get("factor_id"),
                source.get("role"),
                source.get("source_url"),
            )
            sources[key] = source
    return list(sources.values())


def _activity_summary(user_id, granularity):
    period_start, period_end = _period_window(granularity)
    analytics = get_analytics(
        user_id,
        start_date=period_start,
        end_date=period_end,
        granularity=granularity,
    )
    history = analytics["history"]
    categories = sorted(
        history["category_totals"],
        key=lambda item: (-item["total_kg_co2e"], item["category"]),
    )
    total_record_count = ActivityRecord.query.filter_by(user_id=user_id).count()
    annual_estimate_count = analytics["annual_estimates"]["count"]
    activity_countries = {
        country
        for (country,) in db.session.query(ActivityRecord.target_country)
        .filter_by(user_id=user_id)
        .distinct()
        .all()
    }
    coverage_by_country = {
        country: analytics["coverage"]["by_target_country"][country]
        for country in sorted(activity_countries)
        if country in analytics["coverage"]["by_target_country"]
    }
    data_summary = {
        "basis": "dated_activity",
        "granularity": granularity,
        "period": _PERIOD_NAMES[granularity],
        "start_date": period_start.isoformat(),
        "end_date": period_end.isoformat(),
        "total_kg_co2e": analytics["logged_activity_totals"][
            _PERIOD_KEYS[granularity]
        ]["total_kg_co2e"],
        "activity_count": history["activity_count"],
        "category_totals": categories,
        "highest_category": categories[0] if categories else None,
        "proxy_activity_count": history["proxy_activity_count"],
        "incomplete_gas_coverage_activity_count": history[
            "incomplete_gas_coverage_activity_count"
        ],
        "annual_estimates": {
            "count": annual_estimate_count,
            "included": False,
        },
        "all_time_activity_record_count": total_record_count,
        "coverage": {"by_target_country": coverage_by_country},
    }

    if total_record_count == 0:
        reply = (
            "You don't have any dated activity records yet. Start by logging "
            "an activity with its date, quantity, and unit. Annualized "
            "estimates are separate and do not replace activity history."
        )
    elif history["activity_count"] == 0:
        reply = (
            f"No dated activity was logged in your {data_summary['period']} "
            f"period ({data_summary['start_date']} to {data_summary['end_date']}). "
            "Records outside this period are not included in this total."
        )
    else:
        highest = data_summary["highest_category"]
        reply = (
            f"Your {data_summary['period']} logged activity total was "
            f"{data_summary['total_kg_co2e']:.2f} kg CO2e across "
            f"{data_summary['activity_count']} activity record(s), from "
            f"{data_summary['start_date']} to {data_summary['end_date']}."
        )
        if highest:
            reply += (
                f" The highest category was {highest['category']} at "
                f"{highest['total_kg_co2e']:.2f} kg CO2e."
            )
        reply += " Annualized estimates are not included in this activity total."
        if history["proxy_activity_count"]:
            reply += (
                f" {history['proxy_activity_count']} record(s) used "
                "international proxy factors."
            )
        if history["incomplete_gas_coverage_activity_count"]:
            reply += (
                f" {history['incomplete_gas_coverage_activity_count']} "
                "record(s) have incomplete gas coverage."
            )

    return data_summary, reply, _source_metadata_for_categories(
        user_id,
        {item["category"] for item in categories},
    )


def _highest_category(user_id, granularity=None):
    today = (
        datetime.now(timezone.utc)
        .astimezone(ZoneInfo(REPORTING_TIMEZONE))
        .date()
    )
    period_start = period_end = None
    if granularity in _VALID_GRANULARITIES:
        period_start, period_end = _period_window(granularity)
    total_record_count = ActivityRecord.query.filter_by(user_id=user_id).count()
    category_query = db.session.query(
        ActivityRecord.category,
        func.sum(ActivityRecord.emissions_kg_co2e),
        func.count(ActivityRecord.id),
    ).filter(
        ActivityRecord.user_id == user_id,
        ActivityRecord.activity_date <= today,
    )
    if period_start and period_end:
        category_query = category_query.filter(
            ActivityRecord.activity_date >= period_start,
            ActivityRecord.activity_date <= period_end,
        )
    rows = (
        category_query
        .group_by(ActivityRecord.category)
        .all()
    )
    categories = sorted(
        [
            {
                "category": category,
                "total_kg_co2e": float(total or 0),
                "activity_count": count,
            }
            for category, total, count in rows
        ],
        key=lambda item: (-item["total_kg_co2e"], item["category"]),
    )
    data_summary = {
        "basis": "dated_activity",
        "period": (
            _PERIOD_NAMES[granularity]
            if period_start and period_end
            else "all_dated_records_through_today"
        ),
        "as_of_date": today.isoformat(),
        "start_date": period_start.isoformat() if period_start else None,
        "end_date": period_end.isoformat() if period_end else today.isoformat(),
        "category_totals": categories,
        "highest_category": categories[0] if categories else None,
        "all_time_activity_record_count": total_record_count,
        "annualized_estimates_included": False,
    }

    if total_record_count == 0:
        reply = (
            "You don't have any dated activity records yet. Log a dated "
            "activity to identify a highest-emitting category; annualized "
            "estimates are kept separate."
        )
    elif not categories:
        reply = (
            f"There are no dated activities in the selected {data_summary['period']} "
            "window to rank. Future-dated entries are not treated as emissions "
            "already logged."
        )
    else:
        highest = categories[0]
        period_description = (
            f"your {data_summary['period']} window "
            f"({data_summary['start_date']} to {data_summary['end_date']})"
            if period_start and period_end
            else f"your dated activity records through {today.isoformat()}"
        )
        reply = (
            f"In {period_description}, the highest-emitting category was "
            f"{highest['category']} at "
            f"{highest['total_kg_co2e']:.2f} kg CO2e from "
            f"{highest['activity_count']} record(s). Annualized estimates "
            "are not included."
        )
    return data_summary, reply, _source_metadata_for_categories(
        user_id,
        {item["category"] for item in categories},
    )


def _recommendations(user_id):
    recommendation_data = get_activity_recommendations(user_id)
    recommendations = recommendation_data["recommendations"]
    if recommendations and recommendations[0]["category"] == "onboarding":
        reply = recommendations[0]["suggested_action"]
    else:
        summaries = []
        for recommendation in recommendations[:3]:
            summaries.append(
                f"{recommendation['title']}: {recommendation['reasoning']} "
                f"{recommendation['suggested_action']}"
            )
            projection = recommendation["estimated_reduction"]
            if projection["status"] == "projected":
                summaries[-1] += (
                    f" A compatible scenario projects "
                    f"{projection['amount_kg_co2e']:.2f} kg CO2e reduction; "
                    "this is not an achieved reduction."
                )
        reply = "Based on your dated activities: " + " ".join(summaries)
    return {
        "basis": "dated_activity",
        "annualized_estimates_included": False,
        "recommendations": recommendations,
        "coverage": recommendation_data["coverage"],
    }, reply, [
        source
        for recommendation in recommendations
        for source in recommendation["source_metadata"]
    ]


def _suggested_follow_ups(intent):
    return {
        "activity_summary": [
            "Which category was highest in that period?",
            "Show my weekly activity summary.",
        ],
        "highest_category": [
            "Show my weekly activity summary.",
            "Give me recommendations based on my activities.",
        ],
        "recommendations": [
            "How are projected reductions calculated?",
            "Are projected reductions the same as achieved reductions?",
        ],
        "calculation_explanation": [
            "What does kg CO2e mean?",
            "How are annualized estimates different from dated activities?",
        ],
        "activity_basis_explanation": [
            "Show my yearly activity summary.",
            "Are projected reductions counted as actual?",
        ],
        "reduction_status": [
            "Show recommendations supported by my logged activities.",
            "How are activity emissions calculated?",
        ],
        "sustainability_guidance": [
            "Show my highest-emitting category.",
            "Give me recommendations based on my activities.",
        ],
        "greeting": [
            "Show my weekly activity summary.",
            "Explain how EcoTrack calculates emissions.",
        ],
    }.get(
        intent,
        [
            "Ask about your activity summary, emission factors, or sustainability guidance.",
        ],
    )


def _context_for(intent):
    if intent.name not in _VALID_CONTEXT_INTENTS:
        return {}
    context = {"intent": intent.name}
    if intent.name == "activity_summary":
        context["granularity"] = (
            intent.granularity
            if intent.granularity in _VALID_GRANULARITIES
            else "year"
        )
    return context


def generate_assistant_response(message, user_id=None, context=None):
    """Create structured, deterministic responses without storing user messages."""
    intent = recognize_intent(message, context)
    response = {
        "assistant_type": "rule_based",
        "intent": intent.name,
        "reply": "",
        "data_summary": None,
        "suggested_follow_ups": _suggested_follow_ups(intent.name),
        "source_metadata": [],
        "requires_authentication": False,
        "_context": _context_for(intent),
    }

    if intent.name == "greeting":
        response["reply"] = (
            "Hello! I'm Eco Assistant, a rule-based sustainability helper. "
            "I can explain EcoTrack calculations, discuss general guidance, "
            "or summarize your logged activities when you're signed in."
        )
        return response

    if intent.name in {"activity_summary", "highest_category"}:
        if user_id is None:
            response["requires_authentication"] = True
            response["reply"] = (
                "Sign in to view your activity summaries. I don't access or "
                "disclose private activity data for unauthenticated requests."
            )
            return response
        if intent.name == "activity_summary":
            granularity = (
                intent.granularity
                if intent.granularity in _VALID_GRANULARITIES
                else "year"
            )
            summary, reply, sources = _activity_summary(user_id, granularity)
        else:
            summary, reply, sources = _highest_category(
                user_id,
                intent.granularity,
            )
        response.update({
            "reply": reply,
            "data_summary": summary,
            "source_metadata": sources,
        })
        return response

    if intent.name == "recommendations":
        if user_id is None:
            answer, sources = _knowledge_answer(
                _guidance_key(intent.category)
            )
            response["reply"] = (
                answer
                + " Sign in for recommendations based on your own logged activities."
            )
            response["source_metadata"] = sources
            return response
        summary, reply, sources = _recommendations(user_id)
        response.update({
            "reply": reply,
            "data_summary": summary,
            "source_metadata": sources,
        })
        return response

    knowledge_keys = {
        "calculation_explanation": "calculations_and_factors",
        "activity_basis_explanation": "activity_vs_estimate",
        "reduction_status": "projected_vs_achieved",
    }
    if intent.name in knowledge_keys:
        answer, sources = _knowledge_answer(knowledge_keys[intent.name])
        response["reply"] = answer
        response["source_metadata"] = sources
        return response

    if intent.name == "sustainability_guidance":
        answer, sources = _knowledge_answer(_guidance_key(intent.category))
        response["reply"] = answer
        response["source_metadata"] = sources
        return response

    response["reply"] = (
        "I couldn't map that question to a supported Eco Assistant topic. "
        "I'm a rule-based assistant, not a generative AI model. Ask about "
        "logged activity summaries, categories, recommendations, calculation "
        "factors, coverage, or general sustainability guidance."
    )
    return response


def generate_reply(message: str) -> str:
    """Preserve the legacy string-returning chatbot service API."""
    return generate_assistant_response(message)["reply"]
