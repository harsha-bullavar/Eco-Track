from email_validator import EmailNotValidError, validate_email
from sqlalchemy import func

from extensions import db
from models import User


MIN_PASSWORD_LENGTH = 12
MAX_PASSWORD_LENGTH = 128


def normalize_email(value):
    if not isinstance(value, str):
        return None
    try:
        normalized = validate_email(
            value.strip(),
            check_deliverability=False,
        ).normalized.lower()
    except EmailNotValidError:
        return None
    return normalized if len(normalized) <= 120 else None


def register_user(data):
    name = data.get("name")
    email = normalize_email(data.get("email"))
    password = data.get("password")

    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 120:
        return {"success": False, "message": "A valid name is required."}, 400
    if not email:
        return {"success": False, "message": "A valid email address is required."}, 400
    if not isinstance(password, str):
        return {"success": False, "message": "A password is required."}, 400
    if len(password) < MIN_PASSWORD_LENGTH:
        return {
            "success": False,
            "message": f"Password must be at least {MIN_PASSWORD_LENGTH} characters.",
        }, 400
    if len(password) > MAX_PASSWORD_LENGTH:
        return {
            "success": False,
            "message": f"Password must not exceed {MAX_PASSWORD_LENGTH} characters.",
        }, 400

    if db.session.query(User.id).filter(func.lower(User.email) == email).first():
        return {"success": False, "message": "Email already registered"}, 400

    user = User(name=name.strip(), email=email)
    user.set_password(password)
    try:
        db.session.add(user)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return {"success": True, "message": "Registered"}, 201


def authenticate_user(email, password):
    normalized_email = normalize_email(email)
    if not normalized_email or not isinstance(password, str) or not password:
        return None

    user = User.query.filter(
        func.lower(User.email) == normalized_email
    ).first()
    if user and user.check_password(password):
        return user
    return None
