from datetime import date

import pytest


PASSWORD = "Correct Horse Battery 1"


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


def _login(client, email="recommendations@example.com"):
    registration = _request(
        client,
        "POST",
        "/api/register",
        {
            "name": "Recommendation Tester",
            "email": email,
            "password": PASSWORD,
        },
    )
    assert registration.status_code == 201
    login = _request(
        client,
        "POST",
        "/api/login",
        {"email": email, "password": PASSWORD},
    )
    assert login.status_code == 200


def _create_activity(client, *, category, activity_type, amount, unit, factor_id,
                     entry_id, **extra):
    activity = {
        "entry_id": entry_id,
        "category": category,
        "activity_type": activity_type,
        "amount": amount,
        "unit": unit,
        "factor_id": factor_id,
        "activity_date": date.today().isoformat(),
        **extra,
    }
    return _request(
        client,
        "POST",
        "/api/v2/activities",
        {
            "mode": "activity",
            "target_country": "IN",
            "allow_international_proxy": True,
            "activities": [activity],
        },
        {"Idempotency-Key": f"recommend-{entry_id}-001"},
    )


def _by_category(response, category):
    recommendations = response.get_json()["recommendations"]
    return next(
        recommendation
        for recommendation in recommendations
        if recommendation["category"] == category
    )


def test_recommendations_prioritize_logged_emissions_and_project_compatible_savings(
    test_client,
):
    _login(test_client)
    electricity = _create_activity(
        test_client,
        category="electricity",
        activity_type="grid_electricity",
        amount="200",
        unit="kWh",
        factor_id="gb_electricity_grid_2026",
        entry_id="electricity",
    )
    bus = _create_activity(
        test_client,
        category="transport",
        activity_type="average_local_bus",
        amount="100",
        unit="passenger_km",
        factor_id="gb_average_local_bus_2026",
        entry_id="bus",
    )
    assert electricity.status_code == 201
    assert bus.status_code == 201

    response = test_client.get("/api/v2/recommendations")

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["basis"] == "dated_activity"
    assert payload["annualized_estimates_included"] is False
    assert [
        item["category"] for item in payload["recommendations"]
    ] == ["electricity", "transport"]
    assert payload["recommendations"][0]["priority"] == "high"
    assert payload["recommendations"][1]["priority"] == "medium"
    assert payload["recommendations"][0]["data"]["emissions_kg_co2e"] == pytest.approx(
        26.192
    )

    transport = _by_category(response, "transport")
    projection = transport["estimated_reduction"]
    assert projection["status"] == "projected"
    assert projection["amount_kg_co2e"] == pytest.approx(7.059)
    assert projection["basis"].startswith("Same logged passenger-kilometres")
    assert projection["proxy_used"] is True
    assert {source["factor_id"] for source in projection["source_metadata"]} == {
        "gb_average_local_bus_2026",
        "gb_national_rail_2026",
    }
    assert all(
        source["is_international_proxy"]
        for source in projection["source_metadata"]
    )
    assert transport["actual_achieved_reduction"]["status"] == "not_measured"
    assert transport["actual_achieved_reduction"]["amount_kg_co2e"] is None
    assert transport["data"]["share_of_logged_emissions_percent"] == pytest.approx(
        10.151 / (26.192 + 10.151) * 100
    )
    assert payload["coverage"]["unrecorded_categories_are_zero"] is False
    assert payload["coverage"]["by_target_country"]["IN"]["proxy_categories"]


def test_annual_estimates_do_not_replace_empty_activity_onboarding(test_client):
    _login(test_client)
    estimate = _request(
        test_client,
        "POST",
        "/api/v2/estimates",
        {
            "mode": "annualized_estimate",
            "target_country": "IN",
            "allow_international_proxy": True,
            "activities": [{
                "entry_id": "annual-electricity",
                "category": "electricity",
                "activity_type": "grid_electricity",
                "amount": "1000",
                "unit": "kWh",
                "factor_id": "gb_electricity_grid_2026",
                "frequency": "month",
            }],
        },
    )
    assert estimate.status_code == 201

    response = test_client.get("/api/v2/recommendations")

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["annualized_estimates_included"] is False
    assert len(payload["recommendations"]) == 1
    onboarding = payload["recommendations"][0]
    assert onboarding["category"] == "onboarding"
    assert onboarding["estimated_reduction"]["amount_kg_co2e"] is None
    assert payload["coverage"]["recorded_categories"] == []


def test_vehicle_distance_does_not_use_passenger_distance_savings(test_client):
    _login(test_client)
    created = _create_activity(
        test_client,
        category="transport",
        activity_type="average_petrol_car",
        amount="100",
        unit="vehicle_km",
        factor_id="gb_average_petrol_car_2026",
        entry_id="car",
        occupants=2,
    )
    assert created.status_code == 201

    recommendation = _by_category(
        test_client.get("/api/v2/recommendations"),
        "transport",
    )

    assert recommendation["estimated_reduction"]["status"] == "unavailable"
    assert recommendation["estimated_reduction"]["amount_kg_co2e"] is None


def test_proxy_flight_and_waste_recommendations_disclose_limits(test_client):
    _login(test_client)
    flight = _create_activity(
        test_client,
        category="flight",
        activity_type="international_non_uk_economy",
        amount="1000",
        unit="passenger_km",
        factor_id="gb_flight_international_economy_with_rf_2026",
        entry_id="flight",
        origin_country="IN",
        destination_country="FR",
        aviation_effects="with_radiative_forcing",
    )
    waste = _create_activity(
        test_client,
        category="waste",
        activity_type="organic_food_waste",
        amount="10",
        unit="kg",
        factor_id="gb_food_waste_landfill_2026",
        entry_id="waste",
    )
    assert flight.status_code == 201
    assert waste.status_code == 201

    response = test_client.get("/api/v2/recommendations")

    assert response.status_code == 200
    flight_recommendation = _by_category(response, "flight")
    assert flight_recommendation["estimated_reduction"]["status"] == "unavailable"
    assert flight_recommendation["data"]["proxy_activity_count"] == 1
    assert any("International proxy" in notice for notice in flight_recommendation["disclosures"])
    flight_source = flight_recommendation["source_metadata"][0]
    assert flight_source["factor_id"] == "gb_flight_international_economy_with_rf_2026"
    assert flight_source["source_url"].startswith("https://")

    waste_recommendation = _by_category(response, "waste")
    assert waste_recommendation["estimated_reduction"]["amount_kg_co2e"] is None
    assert "lifecycle comparisons" in waste_recommendation["estimated_reduction"]["reason"]
    assert any("not suitable for lifecycle comparisons" in notice
               for notice in waste_recommendation["disclosures"])


def test_recommendations_require_authentication_and_are_user_scoped(
    test_client,
    app,
):
    assert test_client.get("/api/v2/recommendations").status_code == 401

    owner = app.test_client()
    other_user = app.test_client()
    _login(owner, "recommendation-owner@example.com")
    _login(other_user, "recommendation-other@example.com")
    created = _create_activity(
        owner,
        category="electricity",
        activity_type="grid_electricity",
        amount="50",
        unit="kWh",
        factor_id="gb_electricity_grid_2026",
        entry_id="private-electricity",
    )
    assert created.status_code == 201

    owner_recommendations = owner.get("/api/v2/recommendations").get_json()
    other_recommendations = other_user.get("/api/v2/recommendations").get_json()

    assert owner_recommendations["recommendations"][0]["category"] == "electricity"
    assert other_recommendations["recommendations"][0]["category"] == "onboarding"
    assert other_recommendations["coverage"]["recorded_categories"] == []
