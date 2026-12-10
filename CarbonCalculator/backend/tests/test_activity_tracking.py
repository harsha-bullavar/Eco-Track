from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from flask_migrate import upgrade

from application import create_app
from extensions import db
from models import ActivityRecord, FootprintEstimate, FootprintRecord, User


MIGRATIONS_DIR = str(Path(__file__).resolve().parents[1] / "migrations")
REPORTING_TZ = ZoneInfo("Asia/Kolkata")


def _request(client, method, path, payload=None, headers=None):
    request_headers = dict(headers or {})
    if method in {"POST", "PUT", "DELETE"}:
        token = client.get("/api/csrf-token").get_json()["csrf_token"]
        request_headers["X-CSRFToken"] = token
    return client.open(
        path,
        method=method,
        json=payload,
        headers=request_headers,
    )


def _login(client, email="activity@example.com"):
    registration = _request(
        client,
        "POST",
        "/api/register",
        {
            "name": "Activity Tester",
            "email": email,
            "password": "Correct Horse Battery 1",
        },
    )
    assert registration.status_code == 201
    login = _request(
        client,
        "POST",
        "/api/login",
        {"email": email, "password": "Correct Horse Battery 1"},
    )
    assert login.status_code == 200


def _activity_payload(
    *,
    amount="10",
    activity_date=None,
    entry_id="test-entry",
):
    if activity_date is None:
        activity_date = datetime.now(REPORTING_TZ).date().isoformat()
    return {
        "mode": "activity",
        "target_country": "IN",
        "allow_international_proxy": True,
        "activities": [{
            "entry_id": entry_id,
            "category": "electricity",
            "activity_type": "grid_electricity",
            "amount": amount,
            "unit": "kWh",
            "factor_id": "gb_electricity_grid_2026",
            "activity_date": activity_date,
        }],
    }


def _idempotency_headers(key="activity-create-001"):
    return {"Idempotency-Key": key}


def test_activity_crud_persists_server_calculation_and_updates(app, test_client):
    _login(test_client)
    created = _request(
        test_client,
        "POST",
        "/api/v2/activities",
        _activity_payload(),
        _idempotency_headers(),
    )
    assert created.status_code == 201
    body = created.get_json()
    activity_id = body["activity"]["id"]
    assert body["activity"]["emissions_kg_co2e"] == pytest.approx(1.3096)
    assert body["activity"]["input_quantity"] == "10"
    assert body["activity"]["is_international_proxy"] is True
    assert body["activity"]["emission_factor"]["version"] == "DESNZ-GHG-2026-v1"
    assert body["activity"]["source_provenance"]["source_url"].startswith("https://")
    saved_factor = (
        body["activity"]["calculation_provenance"]["result"]["activities"][0]["factor"]
    )
    assert saved_factor["source_url"].startswith("https://")
    assert saved_factor["factor_version"] == "DESNZ-GHG-2026-v1"
    assert body["activity"]["created_at"].endswith("Z")

    fetched = test_client.get(f"/api/v2/activities/{activity_id}")
    assert fetched.status_code == 200
    assert fetched.get_json()["activity"]["id"] == activity_id

    updated_payload = _activity_payload(amount="20", entry_id="updated-entry")
    updated = _request(
        test_client,
        "PUT",
        f"/api/v2/activities/{activity_id}",
        updated_payload,
    )
    assert updated.status_code == 200
    assert updated.get_json()["activity"]["emissions_kg_co2e"] == pytest.approx(2.6192)
    assert updated.get_json()["activity"]["input_quantity"] == "20"

    listed = test_client.get("/api/v2/activities?category=electricity&page=1&per_page=5")
    assert listed.status_code == 200
    assert listed.get_json()["pagination"]["total"] == 1

    deleted = _request(
        test_client,
        "DELETE",
        f"/api/v2/activities/{activity_id}",
    )
    assert deleted.status_code == 200
    assert test_client.get(f"/api/v2/activities/{activity_id}").status_code == 404
    with app.app_context():
        assert ActivityRecord.query.count() == 0


def test_activity_endpoint_requires_authentication_and_server_owned_emissions(test_client):
    unauthorized = _request(
        test_client,
        "POST",
        "/api/v2/activities",
        _activity_payload(),
        _idempotency_headers(),
    )
    assert unauthorized.status_code == 401

    _login(test_client)
    tampered_payload = _activity_payload()
    tampered_payload["activities"][0]["emissions_kg_co2e"] = 0
    rejected = _request(
        test_client,
        "POST",
        "/api/v2/activities",
        tampered_payload,
        _idempotency_headers(),
    )
    assert rejected.status_code == 400
    assert test_client.get("/api/v2/activities").get_json()["pagination"]["total"] == 0


def test_all_private_tracking_read_endpoints_require_authentication(test_client):
    assert test_client.get("/api/v2/activities").status_code == 401
    assert test_client.get("/api/v2/activities/1").status_code == 401
    assert test_client.get("/api/v2/estimates").status_code == 401
    assert test_client.get("/api/v2/analytics").status_code == 401


def test_activity_idempotency_replays_identical_body_and_rejects_reuse(test_client):
    _login(test_client)
    key = "activity-create-002"
    first = _request(
        test_client,
        "POST",
        "/api/v2/activities",
        _activity_payload(),
        _idempotency_headers(key),
    )
    replay = _request(
        test_client,
        "POST",
        "/api/v2/activities",
        _activity_payload(),
        _idempotency_headers(key),
    )
    assert first.status_code == 201
    assert replay.status_code == 200
    assert replay.headers["Idempotent-Replay"] == "true"
    assert replay.get_json()["activity"]["id"] == first.get_json()["activity"]["id"]

    conflict = _request(
        test_client,
        "POST",
        "/api/v2/activities",
        _activity_payload(amount="11"),
        _idempotency_headers(key),
    )
    assert conflict.status_code == 409
    assert test_client.get("/api/v2/activities").get_json()["pagination"]["total"] == 1


def test_activity_ownership_is_enforced_for_read_update_delete(app):
    owner = app.test_client()
    other_user = app.test_client()
    _login(owner, "owner@example.com")
    _login(other_user, "other@example.com")
    created = _request(
        owner,
        "POST",
        "/api/v2/activities",
        _activity_payload(),
        _idempotency_headers(),
    )
    activity_id = created.get_json()["activity"]["id"]

    assert other_user.get(f"/api/v2/activities/{activity_id}").status_code == 404
    assert _request(
        other_user,
        "PUT",
        f"/api/v2/activities/{activity_id}",
        _activity_payload(amount="50"),
    ).status_code == 404
    assert _request(
        other_user,
        "DELETE",
        f"/api/v2/activities/{activity_id}",
    ).status_code == 404
    assert other_user.get("/api/v2/activities").get_json()["pagination"]["total"] == 0

    with app.app_context():
        assert ActivityRecord.query.count() == 1


def test_estimates_are_persisted_separately_and_not_in_activity_analytics(
    app,
    test_client,
):
    _login(test_client)
    estimate_payload = {
        "mode": "annualized_estimate",
        "target_country": "IN",
        "allow_international_proxy": True,
        "activities": [{
            "entry_id": "monthly-electricity",
            "category": "electricity",
            "activity_type": "grid_electricity",
            "amount": "10",
            "unit": "kWh",
            "factor_id": "gb_electricity_grid_2026",
            "frequency": "month",
        }],
    }
    saved = _request(
        test_client,
        "POST",
        "/api/v2/estimates",
        estimate_payload,
    )
    assert saved.status_code == 201
    estimate = saved.get_json()["estimate"]
    assert estimate["basis"] == "annualized_estimate"
    assert estimate["total_kg_co2e_per_year"] == pytest.approx(15.7152)
    assert estimate["proxy_used"] is True
    assert "food" in estimate["coverage_notice"]
    assert estimate["coverage"]["target_country"] == "IN"
    saved_factor = (
        estimate["calculation_provenance"]["result"]["activities"][0]["factor"]
    )
    assert saved_factor["factor_version"] == "DESNZ-GHG-2026-v1"

    logged = _request(
        test_client,
        "POST",
        "/api/v2/activities",
        _activity_payload(),
        _idempotency_headers(),
    )
    assert logged.status_code == 201
    analytics = test_client.get("/api/v2/analytics").get_json()
    assert analytics["logged_activity_totals"]["daily"]["total_kg_co2e"] == pytest.approx(1.3096)
    assert analytics["annual_estimates"]["count"] == 1
    assert analytics["annual_estimates"]["included_in_logged_activity_totals"] is False
    assert len(test_client.get("/api/v2/activities").get_json()["activities"]) == 1
    assert len(test_client.get("/api/v2/estimates").get_json()["estimates"]) == 1

    other_user = app.test_client()
    _login(other_user, "other-estimate@example.com")
    assert other_user.get("/api/v2/estimates").get_json()["pagination"]["total"] == 0
    assert other_user.get("/api/v2/analytics").get_json()["annual_estimates"]["count"] == 0

    with app.app_context():
        assert FootprintEstimate.query.count() == 1
        assert ActivityRecord.query.count() == 1


def test_analytics_daily_weekly_monthly_yearly_categories_and_trends(test_client):
    _login(test_client)
    today = datetime.now(REPORTING_TZ).date().isoformat()
    created = _request(
        test_client,
        "POST",
        "/api/v2/activities",
        _activity_payload(activity_date=today),
        _idempotency_headers(),
    )
    assert created.status_code == 201

    analytics = test_client.get(
        f"/api/v2/analytics?start_date={today}&end_date={today}&granularity=week"
    ).get_json()
    totals = analytics["logged_activity_totals"]
    assert totals["daily"]["activity_count"] == 1
    assert totals["weekly"]["activity_count"] == 1
    assert totals["monthly"]["activity_count"] == 1
    assert totals["yearly"]["activity_count"] == 1
    assert analytics["history"]["category_totals"][0]["category"] == "electricity"
    assert analytics["history"]["trends"][0]["activity_count"] == 1
    assert analytics["timezone"] == "Asia/Kolkata"
    assert analytics["coverage"]["unavailable_categories"] == ["food"]


def test_missing_factor_does_not_create_activity(test_client):
    _login(test_client)
    payload = _activity_payload()
    payload["activities"][0]["factor_id"] = "unverified_india_factor"
    response = _request(
        test_client,
        "POST",
        "/api/v2/activities",
        payload,
        _idempotency_headers(),
    )
    assert response.status_code == 422
    assert response.get_json()["code"] == "emission_factor_unavailable"
    assert test_client.get("/api/v2/activities").get_json()["pagination"]["total"] == 0


def test_additive_migration_preserves_existing_legacy_records(tmp_path):
    database_path = tmp_path / "legacy.sqlite"

    class MigrationConfig:
        TESTING = True
        SECRET_KEY = "temporary-migration-test-secret"
        SQLALCHEMY_DATABASE_URI = "sqlite:///" + database_path.as_posix()
        SQLALCHEMY_TRACK_MODIFICATIONS = False
        SESSION_COOKIE_SECURE = False
        SESSION_COOKIE_HTTPONLY = True
        SESSION_COOKIE_SAMESITE = "Lax"
        WTF_CSRF_ENABLED = True
        RATELIMIT_ENABLED = False
        RATELIMIT_STORAGE_URI = "memory://"
        ENVIRONMENT = "testing"

    migration_app = create_app(MigrationConfig)
    with migration_app.app_context():
        User.__table__.create(db.engine)
        FootprintRecord.__table__.create(db.engine)
        user = User(name="Legacy User", email="legacy@example.com")
        user.set_password("Correct Horse Battery 1")
        db.session.add(user)
        db.session.flush()
        legacy_record = FootprintRecord(
            user_id=user.id,
            travel_footprint=1.0,
            energy_footprint=2.0,
            food_footprint=3.0,
            total_footprint=6.0,
        )
        db.session.add(legacy_record)
        db.session.commit()
        saved_record_id = legacy_record.id

        upgrade(directory=MIGRATIONS_DIR)
        db.session.expire_all()

        assert db.inspect(db.engine).has_table("activity_record")
        assert db.inspect(db.engine).has_table("footprint_estimate")
        activity_indexes = {
            index["name"]
            for index in db.inspect(db.engine).get_indexes("activity_record")
        }
        assert activity_indexes == {
            "ix_activity_user_date",
            "ix_activity_user_category_date",
        }
        estimate_indexes = {
            index["name"]
            for index in db.inspect(db.engine).get_indexes("footprint_estimate")
        }
        assert "ix_estimate_user_created" in estimate_indexes
        preserved = db.session.get(FootprintRecord, saved_record_id)
        assert preserved is not None
        assert preserved.total_footprint == 6.0
        assert db.session.query(User).filter_by(email="legacy@example.com").count() == 1

