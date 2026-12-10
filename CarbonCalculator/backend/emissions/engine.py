from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache

from emissions.categories import electricity, flight, food, fuels, transport, waste
from emissions.exceptions import MissingEmissionFactor
from emissions.factor_registry import FactorRegistry
from emissions.schemas import parse_calculation_request


ANNUALIZATION_FACTORS = {
    "day": Decimal("365"),
    "week": Decimal("365") / Decimal("7"),
    "month": Decimal("12"),
    "year": Decimal("1"),
}

CATEGORY_CALCULATORS = {
    "transport": transport.calculate,
    "electricity": electricity.calculate,
    "lpg": fuels.calculate,
    "natural_gas": fuels.calculate,
    "flight": flight.calculate,
    "food": food.calculate,
    "waste": waste.calculate,
}


@dataclass(frozen=True)
class EmissionLine:
    entry_id: str
    category: str
    activity_type: str
    amount: Decimal
    activity_unit: str
    emissions_kg_co2e: Decimal
    activity_date: object
    frequency: str | None
    annualization_factor: Decimal
    factor_id: str | None
    factor_version: str | None
    factor_value: Decimal | None
    factor_unit: str | None
    emissions_basis: str
    gas_coverage: str
    boundary: str | None
    source_url: str | None
    source_download_url: str | None
    source_publisher: str | None
    source_year: int | None
    source_document: str | None
    source_location: str | None
    source_value: Decimal | None
    source_unit: str | None
    source_conversion: str | None
    geography: str | None
    methodology: str | None
    components: dict
    is_proxy: bool


@dataclass(frozen=True)
class CalculationResult:
    mode: str
    target_country: str
    total_kg_co2e: Decimal
    category_totals_kg_co2e: dict
    lines: tuple
    is_estimate: bool

    def to_dict(self):
        return {
            "mode": self.mode,
            "target_country": self.target_country,
            "unit": "kg CO2e",
            "period": "kg CO2e/year" if self.is_estimate else "activity total (kg CO2e)",
            "basis": (
                "annualized_estimate"
                if self.is_estimate
                else "dated_activity"
            ),
            "is_estimate": self.is_estimate,
            "total_kg_co2e": float(self.total_kg_co2e),
            "category_totals_kg_co2e": {
                category: float(value)
                for category, value in self.category_totals_kg_co2e.items()
            },
            "activities": [
                {
                    "entry_id": line.entry_id,
                    "category": line.category,
                    "activity_type": line.activity_type,
                    "amount": str(line.amount),
                    "unit": line.activity_unit,
                    "activity_date": (
                        line.activity_date.isoformat()
                        if line.activity_date is not None
                        else None
                    ),
                    "frequency": line.frequency,
                    "annualization_factor": str(line.annualization_factor),
                    "emissions_kg_co2e": float(line.emissions_kg_co2e),
                    "factor": (
                        {
                            "factor_id": line.factor_id,
                            "factor_value": str(line.factor_value),
                            "factor_unit": line.factor_unit,
                            "factor_version": line.factor_version,
                            "emissions_basis": line.emissions_basis,
                            "gas_coverage": line.gas_coverage,
                            "boundary": line.boundary,
                            "source_url": line.source_url,
                            "source_download_url": line.source_download_url,
                            "source_publisher": line.source_publisher,
                            "source_year": line.source_year,
                            "source_document": line.source_document,
                            "source_location": line.source_location,
                            "source_value": (
                                str(line.source_value)
                                if line.source_value is not None
                                else None
                            ),
                            "source_unit": line.source_unit,
                            "source_conversion": line.source_conversion,
                            "geographic_applicability": line.geography,
                            "methodology": line.methodology,
                            "components_kg_co2e_per_unit": {
                                gas: float(value)
                                for gas, value in line.components.items()
                            },
                        }
                        if line.factor_id
                        else None
                    ),
                    "is_international_proxy": line.is_proxy,
                }
                for line in self.lines
            ],
            "proxy_notice": (
                "One or more United Kingdom factors were explicitly used as international proxies."
                if any(line.is_proxy for line in self.lines)
                else None
            ),
            "coverage_notice": (
                "One or more factors cover CO2 only; total CO2e coverage is incomplete."
                if any(line.emissions_basis == "co2_only" for line in self.lines)
                else None
            ),
        }


@lru_cache(maxsize=1)
def get_default_registry():
    return FactorRegistry.from_file()


def calculate_footprint(data, registry=None):
    request = parse_calculation_request(data)
    registry = registry or get_default_registry()
    lines = []
    category_totals = {}

    for activity in request.activities:
        multiplier = (
            ANNUALIZATION_FACTORS[activity.frequency]
            if request.mode == "annualized_estimate"
            else Decimal("1")
        )
        factor = None
        is_proxy = False

        if activity.amount != 0:
            if not activity.factor_id:
                raise MissingEmissionFactor(
                    f"A verified factor_id is required for {activity.category}."
                )
            factor, is_proxy = registry.get(
                factor_id=activity.factor_id,
                category=activity.category,
                activity_type=activity.activity_type,
                activity_unit=activity.unit,
                target_country=request.target_country,
                allow_international_proxy=request.allow_international_proxy,
            )

        if factor is None and activity.amount == 0:
            emissions = Decimal("0")
        elif activity.category == "flight":
            emissions = flight.calculate(activity, factor)
        elif activity.category == "food":
            emissions = food.calculate(activity, factor)
        elif factor is None:
            emissions = Decimal("0")
        else:
            emissions = CATEGORY_CALCULATORS[activity.category](activity, factor)
        emissions *= multiplier

        line = EmissionLine(
            entry_id=activity.entry_id,
            category=activity.category,
            activity_type=activity.activity_type,
            amount=activity.amount,
            activity_unit=activity.unit,
            emissions_kg_co2e=emissions,
            activity_date=activity.activity_date,
            frequency=activity.frequency,
            annualization_factor=multiplier,
            factor_id=factor.factor_id if factor else None,
            factor_version=factor.factor_version if factor else None,
            factor_value=factor.factor_value if factor else None,
            factor_unit=factor.factor_unit if factor else None,
            emissions_basis=factor.emissions_basis if factor else "zero_activity",
            gas_coverage=factor.gas_coverage if factor else "No factor applied to zero activity.",
            boundary=factor.boundary if factor else None,
            source_url=factor.source_url if factor else None,
            source_download_url=factor.source_download_url if factor else None,
            source_publisher=factor.source_publisher if factor else None,
            source_year=factor.source_year if factor else None,
            source_document=factor.source_document if factor else None,
            source_location=factor.source_location if factor else None,
            source_value=factor.source_value if factor else None,
            source_unit=factor.source_unit if factor else None,
            source_conversion=factor.source_conversion if factor else None,
            geography=factor.geography if factor else None,
            methodology=factor.methodology if factor else None,
            components=factor.components if factor else {},
            is_proxy=is_proxy,
        )
        lines.append(line)
        category_totals[activity.category] = (
            category_totals.get(activity.category, Decimal("0")) + emissions
        )

    return CalculationResult(
        mode=request.mode,
        target_country=request.target_country,
        total_kg_co2e=sum(
            (line.emissions_kg_co2e for line in lines),
            Decimal("0"),
        ),
        category_totals_kg_co2e=category_totals,
        lines=tuple(lines),
        is_estimate=request.mode == "annualized_estimate",
    )
