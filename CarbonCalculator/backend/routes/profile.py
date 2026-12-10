from flask import Blueprint, current_app, redirect, send_from_directory, session, url_for


profile_bp = Blueprint("profile", __name__)


@profile_bp.route("/profile.html")
def serve_profile():
    if not session.get("user_id"):
        return redirect(url_for("pages.serve_login"))
    return send_from_directory(current_app.static_folder, "profile.html")
