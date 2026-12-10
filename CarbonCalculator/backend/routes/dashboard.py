from flask import Blueprint, jsonify, session

from services.dashboard_service import (
    get_activities,
    get_history,
    get_recommendations,
    get_stats,
)


dashboard_bp = Blueprint("dashboard", __name__)


def unauthorized_response():
    return jsonify({"success": False, "message": "Unauthorized"}), 401


@dashboard_bp.route("/api/history", methods=["GET"])
def api_history():
    user_id = session.get("user_id")
    if not user_id:
        return unauthorized_response()
    return jsonify(get_history(user_id))


@dashboard_bp.route("/api/activities", methods=["GET"])
def api_activities():
    user_id = session.get("user_id")
    if not user_id:
        return unauthorized_response()
    return jsonify(get_activities(user_id))


@dashboard_bp.route("/api/recommendations", methods=["GET"])
def api_recommendations():
    user_id = session.get("user_id")
    if not user_id:
        return unauthorized_response()
    return jsonify(get_recommendations(user_id))


@dashboard_bp.route("/api/stats", methods=["GET"])
def api_stats():
    user_id = session.get("user_id")
    if not user_id:
        return unauthorized_response()
    return jsonify(get_stats(user_id))
