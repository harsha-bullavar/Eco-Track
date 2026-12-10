from flask import Blueprint, current_app, redirect, render_template, send_from_directory, session, url_for


pages_bp = Blueprint("pages", __name__)

PROTECTED_LEGACY_PAGES = {
    "dashboard.html",
    "profile.html",
    "calculator.html",
    "results.html",
    "recommendations.html",
    "chat.html",
    "index.html",
}


@pages_bp.route("/")
def serve_index():
    if not session.get("user_id"):
        return render_template("home.html")
    return render_template("index.html")


@pages_bp.route("/dashboard")
def serve_dashboard():
    if not session.get("user_id"):
        return redirect(url_for("pages.serve_login"))
    return render_template("dashboard.html")


@pages_bp.route("/login")
def serve_login():
    return render_template("login.html")


@pages_bp.route("/register")
def serve_register():
    return render_template("register.html")


@pages_bp.route("/<path:filename>")
def serve_static_files(filename):
    normalized = filename.lower()
    if normalized in PROTECTED_LEGACY_PAGES and not session.get("user_id"):
        return redirect(url_for("pages.serve_login"))
    return send_from_directory(current_app.static_folder, filename)
