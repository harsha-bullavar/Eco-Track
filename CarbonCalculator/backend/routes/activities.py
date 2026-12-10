import math
from datetime import date

from flask import Blueprint, jsonify, request, session

from emissions.exceptions import CalculationInputError, MissingEmissionFactor
from emissions.schemas import ALLOWED_CATEGORIES, ISO_DATE
from extensions import db, limiter
from models import User
from services.activity_tracking_service import (
    IdempotencyConflict,
    create_activity,
    create_estimate,
    get_activity,
    get_analytics,
    list_activities,
    list_estimates,
    update_activity,
)
from services.recommendation_service import get_activity_recommendations


activities_bp = Blueprint("activities", __name__)


def _authenticated_user_id():
    user_id = session.get("user_id")
    if isinstance(user_id, bool) or not isinstance(user_id, int):
        return None
    return user_id if db.session.get(User, user_id) else None


def _unauthorized_response():
    return jsonify({"success": False, "message": "Authentication is required."}), 401


def _not_found_response():
    return jsonify({"success": False, "message": "The requested record was not found."}), 404


def _calculation_error_response(error):
    if isinstance(error, MissingEmissionFactor):
        return jsonify({
            "success": False,
            "code": "emission_factor_unavailable",
            "message": str(error),
        }), 422
    return jsonify({"success": False, "message": str(error)}), 400


def _pagination():
    try:
        page = int(request.args.get("page", "1"))
        per_page = int(request.args.get("per_page", "20"))
    except ValueError:
        return None, None, (
            jsonify({"success": False, "message": "page and per_page must be integers."}),
            400,
        )
    if page < 1 or not 1 <= per_page <= 100:
        return None, None, (
            jsonify({
                "success": False,
                "message": "page must be positive and per_page must be between 1 and 100.",
            }),
            400,
        )
    return page, per_page, None


def _optional_date(value, field):
    if value is None:
        return None, None
    if not isinstance(value, str) or not ISO_DATE.fullmatch(value):
        return None, (
            jsonify({
                "success": False,
                "message": f"{field} must use YYYY-MM-DD.",
            }),
            400,
        )
    try:
        return date.fromisoformat(value), None
    except ValueError:
        return None, (
            jsonify({
                "success": False,
                "message": f"{field} must be a valid calendar date.",
            }),
            400,
        )


def _pagination_response(page, per_page, total):
    return {
        "page": page,
        "per_page": per_page,
        "total": total,
        "pages": math.ceil(total / per_page) if total else 0,
    }


@activities_bp.route("/api/v2/activities", methods=["POST"])
@limiter.limit("30 per minute")
def create_activity_endpoint():
    user_id = _authenticated_user_id()
    if user_id is None:
        return _unauthorized_response()
    try:
        record, replayed = create_activity(
            user_id,
            request.get_json(silent=True),
            request.headers.get("Idempotency-Key"),
        )
    except CalculationInputError as error:
        return _calculation_error_response(error)
    except MissingEmissionFactor as error:
        return _calculation_error_response(error)
    except IdempotencyConflict as error:
        return jsonify({
            "success": False,
            "code": "idempotency_conflict",
            "message": str(error),
        }), 409
    response = jsonify({
        "success": True,
        "activity": record.to_dict(),
        "idempotent_replay": replayed,
    })
    response.status_code = 200 if replayed else 201
    if replayed:
        response.headers["Idempotent-Replay"] = "true"
    return response


@activities_bp.route("/api/v2/activities", methods=["GET"])
@limiter.limit("60 per minute")
def get_activities_endpoint():
    user_id = _authenticated_user_id()
    if user_id is None:
        return _unauthorized_response()
    page, per_page, error = _pagination()
    if error:
        return error

    category = request.args.get("category")
    if category is not None and category not in ALLOWED_CATEGORIES:
        return jsonify({"success": False, "message": "category is not supported."}), 400
    start_date, error = _optional_date(request.args.get("start_date"), "start_date")
    if error:
        return error
    end_date, error = _optional_date(request.args.get("end_date"), "end_date")
    if error:
        return error
    if start_date and end_date and start_date > end_date:
        return jsonify({
            "success": False,
            "message": "start_date must be on or before end_date.",
        }), 400

    records, total = list_activities(
        user_id,
        page,
        per_page,
        category,
        start_date,
        end_date,
    )
    return jsonify({
        "success": True,
        "activities": [record.to_dict() for record in records],
        "pagination": _pagination_response(page, per_page, total),
        "timezone": "Asia/Kolkata",
    })


@activities_bp.route("/api/v2/activities/<int:activity_id>", methods=["GET"])
@limiter.limit("60 per minute")
def get_activity_endpoint(activity_id):
    user_id = _authenticated_user_id()
    if user_id is None:
        return _unauthorized_response()
    record = get_activity(user_id, activity_id)
    if record is None:
        return _not_found_response()
    return jsonify({"success": True, "activity": record.to_dict()})


@activities_bp.route("/api/v2/activities/<int:activity_id>", methods=["PUT"])
@limiter.limit("30 per minute")
def update_activity_endpoint(activity_id):
    user_id = _authenticated_user_id()
    if user_id is None:
        return _unauthorized_response()
    record = get_activity(user_id, activity_id)
    if record is None:
        return _not_found_response()
    try:
        record = update_activity(record, request.get_json(silent=True))
    except CalculationInputError as error:
        return _calculation_error_response(error)
    except MissingEmissionFactor as error:
        return _calculation_error_response(error)
    return jsonify({"success": True, "activity": record.to_dict()})


@activities_bp.route("/api/v2/activities/<int:activity_id>", methods=["DELETE"])
@limiter.limit("20 per minute")
def delete_activity_endpoint(activity_id):
    user_id = _authenticated_user_id()
    if user_id is None:
        return _unauthorized_response()
    record = get_activity(user_id, activity_id)
    if record is None:
        return _not_found_response()
    db.session.delete(record)
    db.session.commit()
    return jsonify({"success": True, "deleted_id": activity_id})


@activities_bp.route("/api/v2/estimates", methods=["POST"])
@limiter.limit("20 per minute")
def create_estimate_endpoint():
    user_id = _authenticated_user_id()
    if user_id is None:
        return _unauthorized_response()
    try:
        record = create_estimate(user_id, request.get_json(silent=True))
    except CalculationInputError as error:
        return _calculation_error_response(error)
    except MissingEmissionFactor as error:
        return _calculation_error_response(error)
    return jsonify({
        "success": True,
        "estimate": record.to_dict(),
    }), 201


@activities_bp.route("/api/v2/estimates", methods=["GET"])
@limiter.limit("60 per minute")
def get_estimates_endpoint():
    user_id = _authenticated_user_id()
    if user_id is None:
        return _unauthorized_response()
    page, per_page, error = _pagination()
    if error:
        return error
    records, total = list_estimates(user_id, page, per_page)
    return jsonify({
        "success": True,
        "estimates": [record.to_dict() for record in records],
        "pagination": _pagination_response(page, per_page, total),
        "included_in_activity_totals": False,
    })


@activities_bp.route("/api/v2/analytics", methods=["GET"])
@limiter.limit("60 per minute")
def analytics_endpoint():
    user_id = _authenticated_user_id()
    if user_id is None:
        return _unauthorized_response()

    granularity = request.args.get("granularity", "day")
    if granularity not in {"day", "week", "month", "year"}:
        return jsonify({
            "success": False,
            "message": "granularity must be day, week, month, or year.",
        }), 400
    start_date, error = _optional_date(request.args.get("start_date"), "start_date")
    if error:
        return error
    end_date, error = _optional_date(request.args.get("end_date"), "end_date")
    if error:
        return error
    if start_date and end_date and start_date > end_date:
        return jsonify({
            "success": False,
            "message": "start_date must be on or before end_date.",
        }), 400
    try:
        analytics = get_analytics(user_id, start_date, end_date, granularity)
    except CalculationInputError as error:
        return _calculation_error_response(error)
    return jsonify({"success": True, **analytics})


@activities_bp.route("/api/v2/recommendations", methods=["GET"])
@limiter.limit("30 per minute")
def recommendations_endpoint():
    user_id = _authenticated_user_id()
    if user_id is None:
        return _unauthorized_response()
    return jsonify(get_activity_recommendations(user_id))
