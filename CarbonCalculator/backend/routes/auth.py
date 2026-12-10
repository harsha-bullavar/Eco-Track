from flask import Blueprint, jsonify, request, session
from flask_wtf.csrf import generate_csrf

from extensions import db, limiter
from models import User
from services.auth_service import authenticate_user, register_user


auth_bp = Blueprint("auth", __name__)


def request_data():
    if request.is_json:
        data = request.get_json(silent=True)
    else:
        data = request.form
    return data if hasattr(data, "get") else {}


@auth_bp.route("/api/csrf-token", methods=["GET"])
def api_csrf_token():
    return jsonify({"csrf_token": generate_csrf()})


@auth_bp.route("/api/register", methods=["POST"])
@limiter.limit("5 per hour")
def api_register():
    data = request_data()
    result, status_code = register_user(data)
    return jsonify(result), status_code


@auth_bp.route("/api/login", methods=["POST"])
@limiter.limit("5 per minute")
def api_login():
    data = request_data()
    email = data.get("email")
    password = data.get("password")
    if not (email and password):
        return jsonify({"success": False, "message": "Missing fields"}), 400

    user = authenticate_user(email, password)
    if user:
        session.clear()
        session.permanent = True
        session["user_id"] = user.id
        session["user_email"] = user.email
        return jsonify({
            "success": True,
            "message": "Logged in",
            "user": user.to_dict(),
        })
    return jsonify({"success": False, "message": "Invalid credentials"}), 401


@auth_bp.route("/api/logout", methods=["POST"])
def api_logout():
    session.clear()
    session.modified = True
    return jsonify({"success": True, "message": "Logged out"})


@auth_bp.route("/api/auth-status", methods=["GET"])
def api_auth_status():
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"authenticated": False, "user": None})
    user = db.session.get(User, user_id)
    return jsonify({
        "authenticated": bool(user),
        "user": user.to_dict() if user else None,
    })
