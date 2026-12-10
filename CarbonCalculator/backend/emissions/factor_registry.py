from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import json
import os

from emissions.exceptions import FactorDataError, MissingEmissionFactor


FACTOR_DATA_PATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    "data",
    "emission_factors.json",
)


@dataclass(frozen=True)
class EmissionFactor:
    factor_id: str
    category: str
    activity_type: str
    factor_value: Decimal
    activity_unit: str
    factor_unit: str
    geography: str
    proxy_for: tuple
    emissions_basis: str
    gas_coverage: str
    boundary: str
    methodology: str
    factor_version: str
    source_url: str
    source_download_url: str | None
    source_publisher: str
    source_year: int
    source_document: str
    source_sheet: str
    source_location: str
    source_value: Decimal
    source_unit: str
    source_conversion: str | None
    components: dict
    aviation_effects: str | None


class FactorRegistry:
    def __init__(self, factors):
        self._factors = {}
        for raw in factors:
            factor = self._parse_factor(raw)
            if factor.factor_id in self._factors:
                raise FactorDataError(f"Duplicate factor id: {factor.factor_id}")
            self._factors[factor.factor_id] = factor

    @classmethod
    def from_file(cls, path=FACTOR_DATA_PATH):
        try:
            with open(path, "r", encoding="utf-8") as factor_file:
                data = json.load(factor_file, parse_float=Decimal)
        except (OSError, json.JSONDecodeError) as error:
            raise FactorDataError("The emission factor dataset could not be loaded.") from error
        if not isinstance(data, dict) or not isinstance(data.get("factors"), list):
            raise FactorDataError("The emission factor dataset has an invalid structure.")
        return cls(data["factors"])

    @classmethod
    def public_catalog(cls, path=FACTOR_DATA_PATH):
        try:
            with open(path, "r", encoding="utf-8") as factor_file:
                data = json.load(factor_file, parse_float=Decimal)
        except (OSError, json.JSONDecodeError) as error:
            raise FactorDataError("The emission factor dataset could not be loaded.") from error
        if not isinstance(data, dict) or not isinstance(data.get("factors"), list):
            raise FactorDataError("The emission factor dataset has an invalid structure.")
        cls(data["factors"])
        return _json_safe({
            "dataset_version": data.get("dataset_version"),
            "last_source_reviewed": data.get("last_source_reviewed"),
            "factors": data["factors"],
            "unavailable_factors": data.get("unavailable_factors", []),
        })

    @staticmethod
    def _parse_factor(raw):
        required = {
            "factor_id",
            "category",
            "activity_type",
            "factor_value",
            "activity_unit",
            "factor_unit",
            "geography",
            "proxy_for",
            "emissions_basis",
            "gas_coverage",
            "boundary",
            "methodology",
            "factor_version",
            "source",
        }
        if not isinstance(raw, dict) or required - set(raw):
            raise FactorDataError("A factor is missing required metadata.")

        source = raw["source"]
        source_fields = {
            "url",
            "publisher",
            "publication_year",
            "document",
            "sheet",
            "location",
            "value",
            "unit",
        }
        if not isinstance(source, dict) or source_fields - set(source):
            raise FactorDataError("A factor source is missing required metadata.")
        if (
            not isinstance(source["url"], str)
            or not source["url"].startswith("https://")
            or not isinstance(source["publisher"], str)
            or not source["publisher"].strip()
            or not isinstance(source["publication_year"], int)
            or source["publication_year"] < 1900
        ):
            raise FactorDataError("A factor source has invalid publisher or publication metadata.")
        if not all(
            isinstance(raw[field], str) and raw[field].strip()
            for field in (
                "factor_id",
                "category",
                "activity_type",
                "activity_unit",
                "factor_unit",
                "geography",
                "boundary",
                "methodology",
                "factor_version",
            )
        ):
            raise FactorDataError("A factor is missing required descriptive metadata.")
        if not isinstance(raw["proxy_for"], list) or not all(
            isinstance(country, str) and len(country) == 2 and country.isupper()
            for country in raw["proxy_for"]
        ):
            raise FactorDataError("proxy_for must contain uppercase ISO country codes.")
        if not isinstance(raw["factor_id"], str):
            raise FactorDataError("factor_id must be a string.")
        if not isinstance(source["unit"], str) or not source["unit"].strip():
            raise FactorDataError("A source factor must declare its unit.")
        if source.get("download_url") is not None and (
            not isinstance(source["download_url"], str)
            or not source["download_url"].startswith("https://")
        ):
            raise FactorDataError("A source download URL must use HTTPS.")

        try:
            factor_value = Decimal(str(raw["factor_value"]))
            source_value = Decimal(str(source["value"]))
        except (InvalidOperation, ValueError):
            raise FactorDataError("A factor value must be a decimal number.")
        if (
            not factor_value.is_finite()
            or factor_value <= 0
            or not source_value.is_finite()
            or source_value <= 0
        ):
            raise FactorDataError("Verified factor values must be finite and positive.")

        if raw["emissions_basis"] not in {
            "co2e",
            "co2_only",
            "co2e_with_aviation_rf",
        }:
            raise FactorDataError("A factor has an unsupported emissions basis.")
        if not isinstance(raw["gas_coverage"], str) or not raw["gas_coverage"].strip():
            raise FactorDataError("A factor must identify its gas coverage.")
        if not isinstance(raw.get("components", {}), dict):
            raise FactorDataError("Factor components must be an object.")
        components = {}
        for gas, value in raw.get("components", {}).items():
            try:
                component_value = Decimal(str(value))
            except (InvalidOperation, ValueError):
                raise FactorDataError("A factor component must be a decimal number.")
            if not component_value.is_finite() or component_value < 0:
                raise FactorDataError("A factor component must be finite and non-negative.")
            components[gas] = component_value

        return EmissionFactor(
            factor_id=raw["factor_id"],
            category=raw["category"],
            activity_type=raw["activity_type"],
            factor_value=factor_value,
            activity_unit=raw["activity_unit"],
            factor_unit=raw["factor_unit"],
            geography=raw["geography"],
            proxy_for=tuple(raw["proxy_for"]),
            emissions_basis=raw["emissions_basis"],
            gas_coverage=raw["gas_coverage"],
            boundary=raw["boundary"],
            methodology=raw["methodology"],
            factor_version=raw["factor_version"],
            source_url=source["url"],
            source_download_url=source.get("download_url"),
            source_publisher=source["publisher"],
            source_year=source["publication_year"],
            source_document=source["document"],
            source_sheet=source["sheet"],
            source_location=source["location"],
            source_value=source_value,
            source_unit=source["unit"],
            source_conversion=raw.get("source_conversion"),
            components=components,
            aviation_effects=raw.get("aviation_effects"),
        )

    def get(
        self,
        factor_id,
        category,
        activity_type,
        activity_unit,
        target_country,
        allow_international_proxy=False,
    ):
        factor = self._factors.get(factor_id)
        if factor is None:
            raise MissingEmissionFactor(
                f"No verified emission factor is available for factor_id={factor_id!r}."
            )
        if (
            factor.category != category
            or factor.activity_type != activity_type
            or factor.activity_unit != activity_unit
        ):
            raise MissingEmissionFactor(
                "The selected factor does not apply to this activity type or unit."
            )

        if factor.geography == target_country:
            is_proxy = False
        elif (
            allow_international_proxy
            and target_country in factor.proxy_for
        ):
            is_proxy = True
        else:
            raise MissingEmissionFactor(
                f"Factor {factor_id!r} applies to {factor.geography}, not "
                f"{target_country}; an explicit international-proxy opt-in is required."
            )
        return factor, is_proxy

    def all_factors(self):
        return tuple(self._factors.values())


def _json_safe(value):
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_safe(item) for item in value]
    return value
