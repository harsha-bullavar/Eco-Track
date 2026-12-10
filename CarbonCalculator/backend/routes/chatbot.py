from datetime import datetime, timezone

from flask import Blueprint, current_app, jsonify, request, session

from extensions import db, limiter
from models import User
from services.chatbot_service import generate_assistant_response


chatbot_bp = Blueprint("chatbot", __name__)


def _authenticated_user_id():
    user_id = session.get("user_id")
    if isinstance(user_id, bool) or not isinstance(user_id, int):
        return None
    return user_id if db.session.get(User, user_id) else None


def _run_assistant(message):
    response = generate_assistant_response(
        message,
        user_id=_authenticated_user_id(),
        context=session.get("eco_assistant_context"),
    )
    context = response.pop("_context", {})
    session.pop("chat_history", None)
    if context:
        session["eco_assistant_context"] = context
    else:
        session.pop("eco_assistant_context", None)
    return response


def _message_from_request():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        data = {}
    message = data.get("message", "")
    if not isinstance(message, str):
        message = ""
    return message.strip()


def _invalid_message_response(message, structured=False):
    reply = (
        "Message must be between 1 and 500 characters."
        if message
        else "Please type a message to get started!"
    )
    response = {
        "success": False,
        "reply": reply,
        "message": "Invalid chat message.",
    }
    if structured:
        response.update({
            "assistant_type": "rule_based",
            "intent": "validation_error",
            "data_summary": None,
            "suggested_follow_ups": [],
            "source_metadata": [],
            "requires_authentication": False,
        })
    return jsonify(response), 400


@chatbot_bp.route("/api/chat", methods=["POST"])
@limiter.limit("20 per minute")
def api_chat():
    message = _message_from_request()
    if not message or len(message) > 500:
        return _invalid_message_response(message)

    try:
        response = _run_assistant(message)
        return jsonify({
            "success": True,
            "reply": response["reply"],
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
    except Exception:
        current_app.logger.exception("Chat request failed")
        return jsonify({
            "success": False,
            "reply": "🔧 Sorry, I encountered an issue. Please try again.",
            "message": "An internal error occurred.",
        }), 500


@chatbot_bp.route("/api/v2/chat", methods=["POST"])
@limiter.limit("20 per minute")
def api_chat_v2():
    message = _message_from_request()
    if not message or len(message) > 500:
        return _invalid_message_response(message, structured=True)

    try:
        response = _run_assistant(message)
        response.update({
            "success": True,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        return jsonify(response)
    except Exception:
        current_app.logger.exception("Eco Assistant request failed")
        return jsonify({
            "success": False,
            "assistant_type": "rule_based",
            "intent": "error",
            "reply": "Eco Assistant could not process that message. Please try again.",
            "data_summary": None,
            "suggested_follow_ups": [],
            "source_metadata": [],
            "requires_authentication": False,
            "message": "An internal error occurred.",
        }), 500
