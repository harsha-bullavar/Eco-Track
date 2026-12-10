from copy import deepcopy
from decimal import Decimal
import json

import pytest

from emissions.engine import calculate_footprint
from emissions.exceptions import FactorDataError, MissingEmissionFactor
from emissions.factor_registry import FACTOR_DATA_PATH, FactorRegistry


def activity_payload(
    category,
    activity_type,
    amount,
    unit,
    factor_id,
    **fields,
):
    activity = {
        "entry_id": "entry-1",
        "category": category,
        "activity_type": activity_type,
        "amount": amount,
        "unit": unit,
        "factor_id": factor_id,
        **fields,
    }
    return {
        "mode": "activity",
        "target_country": "IN",
        "allow_international_proxy": True,
        "activities": [activity],
    }


def test_factor_dataset_has_source_metadata_and_proxy_geography():
    dataset = FactorRegistry.from_file()
    assert dataset.all_factors()
    for factor in dataset.all_factors():
        assert factor.source_url.startswith("https://")
        assert factor.source_publisher
        assert factor.source_year == 2026
        assert factor.factor_version == "DESNZ-GHG-2026-v1"
        assert factor.geography == "GB"
        assert "IN" in factor.proxy_for
        assert factor.boundary
        assert factor.methodology
        assert factor.activity_unit
        assert factor.factor_unit
        assert factor.emissions_basis in {
            "co2e",
            "co2_only",
            "co2e_with_aviation_rf",
        }


def test_factor_registry_rejects_missing_publisher_metadata():
    with open(FACTOR_DATA_PATH, "r", encoding="utf-8") as factor_file:
        dataset = json.load(factor_file)
    invalid_factor = deepcopy(dataset["factors"][0])
    del invalid_factor["source"]["publisher"]
    with pytest.raises(FactorDataError, match="source is missing"):
        FactorRegistry([invalid_factor])


def test_factor_registry_preserves_converted_lpg_source_value():
    registry = FactorRegistry.from_file()
    factor, is_proxy = registry.get(
        "gb_lpg_combustion_2026",
        "lpg",
        "lpg_combustion",
        "kg",
        "IN",
        allow_international_proxy=True,
    )
    assert factor.factor_value == Decimal("2.93936095")
    assert factor.source_value == Decimal("2939.36095")
    assert factor.source_unit == "kg CO2e/tonne"
    assert "divided by 1000" in factor.source_conversion
    assert is_proxy is True


def test_co2_only_factor_is_explicitly_marked_in_result():
    with open(FACTOR_DATA_PATH, "r", encoding="utf-8") as factor_file:
        dataset = json.load(factor_file)
    test_factor = deepcopy(dataset["factors"][0])
    test_factor["factor_id"] = "test_co2_only_grid_factor"
    test_factor["emissions_basis"] = "co2_only"
    test_factor["gas_coverage"] = "CO2 only; excludes CH4 and N2O"
    test_factor["components"] = {"CO2": 0.13096}
    registry = FactorRegistry([test_factor])
    result = calculate_footprint(
        activity_payload(
            "electricity",
            "grid_electricity",
            1,
            "kWh",
            "test_co2_only_grid_factor",
            activity_date="2026-12-08",
        ),
        registry=registry,
    )
    output = result.to_dict()
    assert output["coverage_notice"]
    assert output["activities"][0]["factor"]["emissions_basis"] == "co2_only"


def test_activity_calculation_uses_kg_co2e_without_rounding():
    result = calculate_footprint(activity_payload(
        "electricity",
        "grid_electricity",
        "10",
        "kWh",
        "gb_electricity_grid_2026",
        activity_date="2026-12-08",
    ))
    assert result.total_kg_co2e == Decimal("1.30960")
    output = result.to_dict()
    assert output["basis"] == "dated_activity"
    assert output["period"] == "activity total (kg CO2e)"
    assert output["activities"][0]["factor"]["geographic_applicability"] == "GB"
    assert output["activities"][0]["is_international_proxy"] is True


def test_car_occupancy_allocates_vehicle_emissions_to_one_person():
    result = calculate_footprint(activity_payload(
        "transport",
        "average_petrol_car",
        20,
        "vehicle_km",
        "gb_average_petrol_car_2026",
        activity_date="2026-12-08",
        occupants=2,
    ))
    assert result.total_kg_co2e == Decimal("1.615200")


@pytest.mark.parametrize(
    ("activity_type", "factor_id", "amount", "unit", "expected"),
    [
        ("average_local_bus", "gb_average_local_bus_2026", 20, "passenger_km", 2.0302),
        ("national_rail", "gb_national_rail_2026", 100, "passenger_km", 3.092),
    ],
)
def test_public_transport_factors_are_per_passenger_km(
    activity_type,
    factor_id,
    amount,
    unit,
    expected,
):
    result = calculate_footprint(activity_payload(
        "transport",
        activity_type,
        amount,
        unit,
        factor_id,
        activity_date="2026-12-08",
    ))
    assert float(result.total_kg_co2e) == pytest.approx(expected)


def test_lpg_and_natural_gas_use_declared_mass_and_volume_units():
    lpg = calculate_footprint(activity_payload(
        "lpg",
        "lpg_combustion",
        "14.2",
        "kg",
        "gb_lpg_combustion_2026",
        activity_date="2026-12-08",
    ))
    gas = calculate_footprint(activity_payload(
        "natural_gas",
        "natural_gas_combustion",
        "10",
        "m3",
        "gb_natural_gas_m3_combustion_2026",
        activity_date="2026-12-08",
    ))
    assert float(lpg.total_kg_co2e) == pytest.approx(
        float(Decimal("14.2") * Decimal("2.93936095"))
    )
    assert gas.total_kg_co2e == Decimal("20.26330")


def test_annualized_monthly_electricity_is_distinct_from_activity_total():
    result = calculate_footprint({
        "mode": "annualized_estimate",
        "target_country": "IN",
        "allow_international_proxy": True,
        "activities": [{
            "entry_id": "monthly-electricity",
            "category": "electricity",
            "activity_type": "grid_electricity",
            "amount": 300,
            "unit": "kWh",
            "frequency": "month",
            "factor_id": "gb_electricity_grid_2026",
        }],
    })
    assert result.total_kg_co2e == Decimal("471.456000")
    output = result.to_dict()
    assert output["is_estimate"] is True
    assert output["basis"] == "annualized_estimate"
    assert output["period"] == "kg CO2e/year"
    assert output["activities"][0]["annualization_factor"] == "12"


def test_weekly_annualization_uses_365_day_year():
    result = calculate_footprint({
        "mode": "annualized_estimate",
        "target_country": "GB",
        "activities": [{
            "entry_id": "weekly-car",
            "category": "transport",
            "activity_type": "average_petrol_car",
            "amount": 7,
            "unit": "vehicle_km",
            "frequency": "week",
            "factor_id": "gb_average_petrol_car_2026",
        }],
    })
    expected = Decimal("7") * Decimal("0.16152") * Decimal("365") / Decimal("7")
    assert result.total_kg_co2e == expected


@pytest.mark.parametrize(
    ("factor_id", "effect", "expected"),
    [
        ("gb_flight_international_economy_direct_2026", "direct_only", 64.49),
        ("gb_flight_international_economy_with_rf_2026", "with_radiative_forcing", 109.16),
    ],
)
def test_international_flight_requires_explicit_effect_method(
    factor_id,
    effect,
    expected,
):
    result = calculate_footprint(activity_payload(
        "flight",
        "international_non_uk_economy",
        1000,
        "passenger_km",
        factor_id,
        activity_date="2026-12-08",
        origin_country="IN",
        destination_country="US",
        aviation_effects=effect,
    ))
    assert float(result.total_kg_co2e) == pytest.approx(expected)


def test_flight_rejects_a_factor_with_the_wrong_effect_method():
    with pytest.raises(MissingEmissionFactor, match="does not match aviation_effects"):
        calculate_footprint(activity_payload(
            "flight",
            "international_non_uk_economy",
            1000,
            "passenger_km",
            "gb_flight_international_economy_direct_2026",
            activity_date="2026-12-08",
            origin_country="IN",
            destination_country="US",
            aviation_effects="with_radiative_forcing",
        ))


@pytest.mark.parametrize(
    ("factor_id", "expected"),
    [
        ("gb_food_waste_landfill_2026", 70.033263),
        ("gb_food_waste_composting_2026", 0.900687),
        ("gb_food_waste_anaerobic_digestion_2026", 0.900687),
        ("gb_food_waste_combustion_2026", 0.465358),
    ],
)
def test_food_waste_factor_conversion_from_tonnes_to_kg(factor_id, expected):
    result = calculate_footprint(activity_payload(
        "waste",
        "organic_food_waste",
        100,
        "kg",
        factor_id,
        activity_date="2026-12-08",
    ))
    assert float(result.total_kg_co2e) == pytest.approx(expected)


def test_india_factor_is_rejected_without_explicit_proxy_opt_in():
    payload = activity_payload(
        "electricity",
        "grid_electricity",
        100,
        "kWh",
        "gb_electricity_grid_2026",
        activity_date="2026-12-08",
    )
    payload["allow_international_proxy"] = False
    with pytest.raises(MissingEmissionFactor, match="explicit international-proxy opt-in"):
        calculate_footprint(payload)


def test_unavailable_food_factor_is_rejected():
    with pytest.raises(MissingEmissionFactor, match="No verified emission factor"):
        calculate_footprint(activity_payload(
            "food",
            "food_product_mass",
            1,
            "kg",
            "india_food_factor_not_available",
            activity_date="2026-12-08",
        ))


def test_duplicate_entry_ids_are_rejected_to_prevent_in_request_double_counting():
    payload = activity_payload(
        "electricity",
        "grid_electricity",
        100,
        "kWh",
        "gb_electricity_grid_2026",
        activity_date="2026-12-08",
    )
    payload["activities"].append(dict(payload["activities"][0]))
    with pytest.raises(ValueError, match="entry_id values must be unique"):
        calculate_footprint(payload)


@pytest.mark.parametrize(
    "amount",
    [-1, True, float("nan"), float("inf"), "not-a-number"],
)
def test_v2_api_rejects_invalid_activity_amounts(test_client, csrf_post, amount):
    response = csrf_post("/api/v2/calculate", json=activity_payload(
        "lpg",
        "lpg_combustion",
        amount,
        "kg",
        "gb_lpg_combustion_2026",
        activity_date="2026-12-08",
    ))
    assert response.status_code == 400
    assert response.get_json()["success"] is False


def test_v2_api_reports_missing_india_factor_without_writing_database(
    test_client,
    csrf_post,
    app,
):
    payload = activity_payload(
        "electricity",
        "grid_electricity",
        100,
        "kWh",
        "gb_electricity_grid_2026",
        activity_date="2026-12-08",
    )
    payload["allow_international_proxy"] = False
    response = csrf_post("/api/v2/calculate", json=payload)
    assert response.status_code == 422
    assert response.get_json()["code"] == "emission_factor_unavailable"
    with app.app_context():
        from models import FootprintRecord
        assert FootprintRecord.query.count() == 0


def test_v2_api_returns_proxy_disclosure_and_does_not_change_legacy_contract(
    test_client,
    csrf_post,
):
    response = csrf_post("/api/v2/calculate", json=activity_payload(
        "electricity",
        "grid_electricity",
        10,
        "kWh",
        "gb_electricity_grid_2026",
        activity_date="2026-12-08",
    ))
    assert response.status_code == 200
    result = response.get_json()["result"]
    assert result["total_kg_co2e"] == pytest.approx(1.3096)
    assert result["proxy_notice"]
    assert result["activities"][0]["is_international_proxy"] is True

    legacy = csrf_post("/api/calculate", json={
        "car_km": 0,
        "car_type": "gasoline",
        "public_transit_km": 0,
        "flight_hours": 0,
        "electricity_kwh": 0,
        "natural_gas": 0,
        "diet_type": "average",
    })
    assert legacy.status_code == 200
    legacy_footprint = legacy.get_json()["footprint"]
    assert set(legacy_footprint) == {"travel", "energy", "food", "total"}
    assert legacy_footprint == {
        "travel": 0.0,
        "energy": 0.0,
        "food": 2.5,
        "total": 2.5,
    }
