from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from services.chatbot_intents import recognize_intent


PASSWORD = "Correct Horse Battery 1"
REPORTING_TIMEZONE = ZoneInfo("Asia/Kolkata")


def _request(client, path, payload, csrf=True):
    headers = {}
    if csrf:
        token = client.get("/api/csrf-token").get_json()["csrf_token"]
        headers["X-CSRFToken"] = token
    return client.post(path, json=payload, headers=headers)


def _login(client, email="assistant@example.com"):
    registration = _request(
        client,
        "/api/register",
        {
            "name": "Assistant Tester",
            "email": email,
            "password": PASSWORD,
        },
    )
    assert registration.status_code == 201
    login = _request(
        client,
        "/api/login",
        {"email": email, "password": PASSWORD},
    )
    assert login.status_code == 200


def _create_activity(client, *, category="electricity", amount="10",
                     entry_id="assistant-activity", factor_id=None,
                     activity_date=None):
    factor_id = factor_id or (
        "gb_electricity_grid_2026"
        if category == "electricity"
        else "gb_average_local_bus_2026"
    )
    activity_type = (
        "grid_electricity"
        if category == "electricity"
        else "average_local_bus"
    )
    unit = "kWh" if category == "electricity" else "passenger_km"
    token = client.get("/api/csrf-token").get_json()["csrf_token"]
    return client.post(
        "/api/v2/activities",
        json={
            "mode": "activity",
            "target_country": "IN",
            "allow_international_proxy": True,
            "activities": [{
                "entry_id": entry_id,
                "category": category,
                "activity_type": activity_type,
                "amount": amount,
                "unit": unit,
                "factor_id": factor_id,
                "activity_date": (
                    activity_date
                    or datetime.now(REPORTING_TIMEZONE).date().isoformat()
                ),
            }],
        },
        headers={
            "X-CSRFToken": token,
            "Idempotency-Key": f"assistant-{entry_id}-key",
        },
    )


def _create_estimate(client):
    return _request(
        client,
        "/api/v2/estimates",
        {
            "mode": "annualized_estimate",
            "target_country": "IN",
            "allow_international_proxy": True,
            "activities": [{
                "entry_id": "assistant-estimate",
                "category": "electricity",
                "activity_type": "grid_electricity",
                "amount": "1000",
                "unit": "kWh",
                "factor_id": "gb_electricity_grid_2026",
                "frequency": "month",
            }],
        },
    )


@pytest.mark.parametrize(
    ("message", "intent", "granularity", "category"),
    [
        ("hello", "greeting", None, None),
        ("How much did I emit this week?", "activity_summary", "week", None),
        ("Which category is highest?", "highest_category", None, None),
        ("Give me transport recommendations", "recommendations", None, "transport"),
        ("How are emission factors used?", "calculation_explanation", None, None),
        ("Is a projection an achieved reduction?", "reduction_status", None, None),
        ("Tell me about waste", "sustainability_guidance", None, "waste"),
        ("What is the stock price today?", "unsupported", None, None),
    ],
)
def test_intent_recognition(message, intent, granularity, category):
    result = recognize_intent(message)
    assert result.name == intent
    assert result.granularity == granularity
    assert result.category == category


def test_authenticated_summaries_support_all_periods_and_separate_estimates(
    test_client,
):
    _login(test_client)
    assert _create_activity(
        test_client,
        category="electricity",
        amount="10",
        entry_id="summary-electricity",
    ).status_code == 201
    assert _create_activity(
        test_client,
        category="transport",
        amount="100",
        entry_id="summary-transport",
    ).status_code == 201
    assert _create_estimate(test_client).status_code == 201

    for period in ("daily", "weekly", "monthly", "yearly"):
        response = _request(
            test_client,
            "/api/v2/chat",
            {"message": f"Show my {period} activity summary"},
        )
        assert response.status_code == 200
        payload = response.get_json()
        assert payload["assistant_type"] == "rule_based"
        assert payload["intent"] == "activity_summary"
        assert payload["data_summary"]["period"] == period
        assert payload["data_summary"]["activity_count"] == 2
        assert payload["data_summary"]["highest_category"]["category"] == "transport"
        assert payload["data_summary"]["annual_estimates"] == {
            "count": 1,
            "included": False,
        }
        assert payload["data_summary"]["proxy_activity_count"] == 2


def test_follow_up_context_is_limited_to_non_sensitive_metadata(test_client):
    _login(test_client)
    assert _create_activity(test_client).status_code == 201

    first = _request(
        test_client,
        "/api/v2/chat",
        {"message": "Show my weekly activity summary"},
    )
    assert first.status_code == 200
    follow_up = _request(
        test_client,
        "/api/v2/chat",
        {"message": "What about monthly?"},
    )

    assert follow_up.status_code == 200
    assert follow_up.get_json()["intent"] == "activity_summary"
    assert follow_up.get_json()["data_summary"]["period"] == "monthly"
    with test_client.session_transaction() as stored_session:
        context = stored_session["eco_assistant_context"]
        assert context == {"intent": "activity_summary", "granularity": "month"}
        assert "chat_history" not in stored_session
        assert "assistant-activity" not in repr(dict(stored_session))
        assert "total_kg_co2e" not in repr(dict(stored_session))


def test_no_activity_records_get_onboarding_not_estimate_data(test_client):
    _login(test_client)
    assert _create_estimate(test_client).status_code == 201

    response = _request(
        test_client,
        "/api/v2/chat",
        {"message": "Show my daily activity summary"},
    )

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["data_summary"]["activity_count"] == 0
    assert payload["data_summary"]["all_time_activity_record_count"] == 0
    assert payload["data_summary"]["annual_estimates"] == {
        "count": 1,
        "included": False,
    }
    assert "start by logging" in payload["reply"].lower()


def test_authenticated_recommendations_use_personalized_engine(test_client):
    _login(test_client)
    assert _create_activity(
        test_client,
        category="transport",
        amount="100",
        entry_id="recommend-bus",
    ).status_code == 201

    response = _request(
        test_client,
        "/api/v2/chat",
        {"message": "Give me recommendations based on my activities"},
    )

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["intent"] == "recommendations"
    assert payload["data_summary"]["basis"] == "dated_activity"
    transport = payload["data_summary"]["recommendations"][0]
    assert transport["category"] == "transport"
    assert transport["estimated_reduction"]["status"] == "projected"
    assert "not an achieved reduction" in payload["reply"]


def test_highest_category_respects_requested_period_and_all_time_records(
    test_client,
):
    _login(test_client)
    today = datetime.now(REPORTING_TIMEZONE).date()
    assert _create_activity(
        test_client,
        category="electricity",
        amount="1000",
        entry_id="older-electricity",
        activity_date=(today - timedelta(days=40)).isoformat(),
    ).status_code == 201
    assert _create_activity(
        test_client,
        category="transport",
        amount="100",
        entry_id="current-transport",
    ).status_code == 201

    weekly = _request(
        test_client,
        "/api/v2/chat",
        {"message": "Which category was highest this week?"},
    ).get_json()
    all_time = _request(
        test_client,
        "/api/v2/chat",
        {"message": "Which category is highest?"},
    ).get_json()

    assert weekly["data_summary"]["highest_category"]["category"] == "transport"
    assert weekly["data_summary"]["period"] == "weekly"
    assert all_time["data_summary"]["highest_category"]["category"] == "electricity"
    assert all_time["data_summary"]["period"] == "all_dated_records_through_today"


def test_unauthenticated_private_chat_has_no_data_and_public_guidance_is_available(
    test_client,
):
    private = _request(
        test_client,
        "/api/v2/chat",
        {"message": "Show my weekly activity summary"},
    )
    assert private.status_code == 200
    assert private.get_json()["requires_authentication"] is True
    assert private.get_json()["data_summary"] is None

    public = _request(
        test_client,
        "/api/v2/chat",
        {"message": "How can I reduce waste?"},
    )
    assert public.status_code == 200
    assert public.get_json()["requires_authentication"] is False
    assert public.get_json()["data_summary"] is None
    assert public.get_json()["source_metadata"][0]["source_url"].startswith("https://")
    assert "lifecycle comparisons" in public.get_json()["reply"]


def test_users_cannot_receive_another_users_activity_in_chat(app):
    owner = app.test_client()
    other_user = app.test_client()
    _login(owner, "assistant-owner@example.com")
    _login(other_user, "assistant-other@example.com")
    assert _create_activity(
        owner,
        category="transport",
        amount="100",
        entry_id="owner-bus",
    ).status_code == 201

    response = _request(
        other_user,
        "/api/v2/chat",
        {"message": "Show my weekly activity summary"},
    )
    payload = response.get_json()

    assert response.status_code == 200
    assert payload["data_summary"]["all_time_activity_record_count"] == 0
    assert payload["data_summary"]["activity_count"] == 0
    assert "10.15" not in payload["reply"]


def test_unsupported_questions_are_not_guessed_and_factor_explanations_are_sourced(
    test_client,
):
    unsupported = _request(
        test_client,
        "/api/v2/chat",
        {"message": "Who won an unrelated sports match yesterday?"},
    )
    assert unsupported.status_code == 200
    assert unsupported.get_json()["intent"] == "unsupported"
    assert "rule-based assistant" in unsupported.get_json()["reply"]

    explanation = _request(
        test_client,
        "/api/v2/chat",
        {"message": "How are emission factors used?"},
    )
    assert explanation.status_code == 200
    payload = explanation.get_json()
    assert payload["intent"] == "calculation_explanation"
    assert payload["source_metadata"][0]["source_url"].startswith("https://")
    assert "factor ID" in payload["reply"]


def test_v2_chat_preserves_message_validation_and_csrf(test_client):
    missing_csrf = test_client.post(
        "/api/v2/chat",
        json={"message": "hello"},
    )
    assert missing_csrf.status_code == 400

    too_long = _request(
        test_client,
        "/api/v2/chat",
        {"message": "x" * 501},
    )
    assert too_long.status_code == 400
    assert too_long.get_json()["intent"] == "validation_error"
