import pytest
import secrets

from application import create_app
from extensions import db


class TestingConfig:
    TESTING = True
    SECRET_KEY = secrets.token_urlsafe(32)
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SESSION_COOKIE_SECURE = False
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    WTF_CSRF_ENABLED = True
    RATELIMIT_ENABLED = True
    RATELIMIT_STORAGE_URI = "memory://"
    ENVIRONMENT = "testing"


@pytest.fixture
def app():
    test_app = create_app(TestingConfig)
    with test_app.app_context():
        db.create_all()

    yield test_app

    with test_app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture
def test_client(app):
    return app.test_client()


@pytest.fixture
def csrf_post(test_client):
    def post(path, **kwargs):
        token_response = test_client.get("/api/csrf-token")
        token = token_response.get_json()["csrf_token"]
        headers = dict(kwargs.pop("headers", {}))
        headers["X-CSRFToken"] = token
        return test_client.post(path, headers=headers, **kwargs)

    return post
