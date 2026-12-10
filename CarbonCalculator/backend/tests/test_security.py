import pytest

from application import create_app
from config import ProductionConfig
from models import FootprintRecord


VALID_FOOTPRINT = {
    "car_km": 0,
    "car_type": "gasoline",
    "public_transit_km": 0,
    "flight_hours": 0,
    "electricity_kwh": 0,
    "natural_gas": 0,
    "diet_type": "average",
}


def register_and_login(client, csrf_post, name, email, password):
    registration = csrf_post("/api/register", json={
        "name": name,
        "email": email,
        "password": password,
    })
    assert registration.status_code == 201
    login = csrf_post("/api/login", json={
        "email": email,
        "password": password,
    })
    assert login.status_code == 200


def test_state_changing_request_requires_csrf(test_client):
    response = test_client.post("/api/logout")
    assert response.status_code == 400
    assert response.get_json()["success"] is False
    assert "CSRF" in response.get_json()["message"]


@pytest.mark.parametrize("value", [-1, float("nan"), float("inf"), "not-a-number"])
def test_calculation_rejects_invalid_numeric_input(csrf_post, value):
    payload = dict(VALID_FOOTPRINT, car_km=value)
    response = csrf_post("/api/calculate", json=payload)
    assert response.status_code == 400
    assert response.get_json()["success"] is False
    assert "car_km" in response.get_json()["message"]


def test_calculation_rejects_non_object_payload(csrf_post, app):
    response = csrf_post("/api/calculate", json=["not", "an", "object"])
    assert response.status_code == 400
    assert response.get_json()["success"] is False
    with app.app_context():
        assert FootprintRecord.query.count() == 0


def test_registration_normalizes_email_and_validates_password(csrf_post):
    password = "CarbonSafePassword42!"
    response = csrf_post("/api/register", json={
        "name": "Security Test",
        "email": "  Security.Test@Example.com ",
        "password": password,
    })
    assert response.status_code == 201

    duplicate = csrf_post("/api/register", json={
        "name": "Another Name",
        "email": "security.test@example.com",
        "password": password,
    })
    assert duplicate.status_code == 400

    invalid_email = csrf_post("/api/register", json={
        "name": "Invalid Email",
        "email": "not-an-email",
        "password": password,
    })
    assert invalid_email.status_code == 400

    short_password = csrf_post("/api/register", json={
        "name": "Short Password",
        "email": "short@example.com",
        "password": "short",
    })
    assert short_password.status_code == 400


def test_login_clears_pre_auth_session_and_logout_ends_session(
    test_client,
    csrf_post,
):
    password = "CarbonSafePassword42!"
    csrf_post("/api/register", json={
        "name": "Session Test",
        "email": "session@example.com",
        "password": password,
    })
    with test_client.session_transaction() as session:
        session["pre_auth_state"] = "untrusted"

    login = csrf_post("/api/login", json={
        "email": "session@example.com",
        "password": password,
    })
    assert login.status_code == 200
    cookie = login.headers["Set-Cookie"]
    assert "HttpOnly" in cookie
    assert "SameSite=Lax" in cookie
    assert "Secure" not in cookie
    with test_client.session_transaction() as session:
        assert "pre_auth_state" not in session
        assert session["user_id"] == login.get_json()["user"]["id"]

    logout = csrf_post("/api/logout")
    assert logout.status_code == 200
    with test_client.session_transaction() as session:
        assert not session
    assert test_client.get("/api/auth-status").get_json() == {
        "authenticated": False,
        "user": None,
    }


def test_private_records_are_scoped_to_the_authenticated_user(
    test_client,
    csrf_post,
):
    password = "CarbonSafePassword42!"
    register_and_login(
        test_client,
        csrf_post,
        "User One",
        "one@example.com",
        password,
    )
    assert csrf_post("/api/calculate", json=VALID_FOOTPRINT).status_code == 200
    assert len(test_client.get("/api/history").get_json()) == 1

    assert csrf_post("/api/logout").status_code == 200
    register_and_login(
        test_client,
        csrf_post,
        "User Two",
        "two@example.com",
        password,
    )
    assert test_client.get("/api/history").get_json() == []


def test_login_rate_limit_returns_structured_error(csrf_post):
    for _ in range(5):
        response = csrf_post("/api/login", json={
            "email": "nobody@example.com",
            "password": "wrong-password",
        })
        assert response.status_code == 401

    limited = csrf_post("/api/login", json={
        "email": "nobody@example.com",
        "password": "wrong-password",
    })
    assert limited.status_code == 429
    assert limited.get_json()["success"] is False
    assert "message" in limited.get_json()


def test_registration_rate_limit(csrf_post):
    registration = {
        "name": "Rate Limited",
        "email": "rate-limit@example.com",
        "password": "CarbonSafePassword42!",
    }
    for _ in range(5):
        response = csrf_post("/api/register", json=registration)
        assert response.status_code in {201, 400}

    limited = csrf_post("/api/register", json=registration)
    assert limited.status_code == 429
    assert limited.get_json()["success"] is False


def test_calculation_rate_limit(csrf_post):
    for _ in range(30):
        response = csrf_post("/api/calculate", json=VALID_FOOTPRINT)
        assert response.status_code == 200

    limited = csrf_post("/api/calculate", json=VALID_FOOTPRINT)
    assert limited.status_code == 429
    assert limited.get_json()["success"] is False


def test_chat_rate_limit(csrf_post):
    for _ in range(20):
        response = csrf_post("/api/chat", json={"message": "hello"})
        assert response.status_code == 200

    limited = csrf_post("/api/chat", json={"message": "hello"})
    assert limited.status_code == 429
    assert limited.get_json()["success"] is False


def test_api_internal_errors_do_not_expose_exception_details(
    csrf_post,
    monkeypatch,
):
    def fail_with_sensitive_detail(*args, **kwargs):
        raise RuntimeError("private database connection detail")

    monkeypatch.setattr(
        "routes.calculator.calculate_and_save_footprint",
        fail_with_sensitive_detail,
    )
    response = csrf_post("/api/calculate", json=VALID_FOOTPRINT)
    assert response.status_code == 500
    assert "private database connection detail" not in response.get_data(as_text=True)
    assert "Traceback" not in response.get_data(as_text=True)


def test_api_responses_have_security_headers_and_no_cors_access(test_client):
    response = test_client.get(
        "/api/auth-status",
        headers={"Origin": "https://untrusted.example"},
    )
    assert response.status_code == 200
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert "Content-Security-Policy" in response.headers
    assert response.headers["Cache-Control"] == "no-store"
    assert "Access-Control-Allow-Origin" not in response.headers


def test_frontend_security_helper_and_assets_are_served(test_client):
    helper = test_client.get("/js/chat.js")
    assert helper.status_code == 200
    assert "csrfFetch" in helper.get_data(as_text=True)
    assert test_client.get("/js/auth.js").status_code == 200
    assert test_client.get("/css/style.css").status_code == 200


def test_environment_cookie_settings(monkeypatch):
    monkeypatch.setenv("FLASK_CONFIG", "development")
    monkeypatch.setenv("FLASK_SECRET_KEY", "d" * 48)
    monkeypatch.setenv("RATELIMIT_STORAGE_URI", "memory://")
    development = create_app()
    assert development.config["DEBUG"] is True
    assert development.config["SESSION_COOKIE_SECURE"] is False
    assert development.config["SESSION_COOKIE_HTTPONLY"] is True
    assert development.config["SESSION_COOKIE_SAMESITE"] == "Lax"
    development_response = development.test_client().get("/api/csrf-token")
    development_cookie = development_response.headers["Set-Cookie"]
    assert "HttpOnly" in development_cookie
    assert "SameSite=Lax" in development_cookie
    assert "Secure" not in development_cookie

    monkeypatch.setenv("FLASK_CONFIG", "production")
    monkeypatch.setenv("FLASK_SECRET_KEY", "p" * 48)
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
    monkeypatch.setenv(
        "RATELIMIT_STORAGE_URI",
        "redis://localhost:6379/0",
    )
    production = create_app()
    assert production.config["DEBUG"] is False
    assert production.config["SESSION_COOKIE_SECURE"] is True
    assert ProductionConfig.DEBUG is False
    assert ProductionConfig.SESSION_COOKIE_SECURE is True
    production_response = production.test_client().get("/api/csrf-token")
    production_cookie = production_response.headers["Set-Cookie"]
    assert "HttpOnly" in production_cookie
    assert "SameSite=Lax" in production_cookie
    assert "Secure" in production_cookie


def test_app_rejects_missing_secret_key():
    with pytest.raises(RuntimeError, match="FLASK_SECRET_KEY"):
        create_app({
            "SECRET_KEY": None,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        })


def test_app_requires_explicit_environment_configuration(monkeypatch):
    monkeypatch.delenv("FLASK_CONFIG", raising=False)
    with pytest.raises(RuntimeError, match="Set FLASK_CONFIG explicitly"):
        create_app()


def test_legacy_private_html_routes_require_session(test_client):
    assert test_client.get("/dashboard").status_code == 302
    assert test_client.get("/dashboard.html").status_code == 302
    assert test_client.get("/profile.html").status_code == 302
