from datetime import datetime, timezone
import json
from werkzeug.security import generate_password_hash, check_password_hash

from extensions import db


def utc_now():
    return datetime.now(timezone.utc)


def _utc_iso(value):
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _json_value(value):
    return json.loads(value) if value else {}


def _decimal_text(value):
    normalized = value.normalize()
    return format(normalized, "f") if normalized else "0"


class FootprintRecord(db.Model):
    """
    Stores a single carbon footprint calculation.
    """
    id = db.Column(db.Integer, primary_key=True)
    
    # In a real app, this would link to a User
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    
    # Footprint breakdown
    travel_footprint = db.Column(db.Float, nullable=False)
    energy_footprint = db.Column(db.Float, nullable=False)
    food_footprint = db.Column(db.Float, nullable=False)
    total_footprint = db.Column(db.Float, nullable=False)
    
    # Recommendations given
    recommendations = db.Column(db.Text, nullable=True) # Store tips as a JSON string
    
    # Timestamp
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    def to_dict(self):
        """Serializes the object to a dictionary."""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "travel_footprint": self.travel_footprint,
            "energy_footprint": self.energy_footprint,
            "food_footprint": self.food_footprint,
            "total_footprint": self.total_footprint,
            "unit": "t CO2e/year",
            "basis": "legacy_annualized_estimate",
            "recommendations": self.recommendations,
            "created_at": self.created_at.isoformat()
        }

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "created_at": self.created_at.isoformat()
        }


class ActivityRecord(db.Model):
    __tablename__ = "activity_record"
    __table_args__ = (
        db.CheckConstraint("input_quantity >= 0", name="ck_activity_quantity_nonnegative"),
        db.CheckConstraint("emissions_kg_co2e >= 0", name="ck_activity_emissions_nonnegative"),
        db.UniqueConstraint("user_id", "idempotency_key", name="uq_activity_user_idempotency"),
        db.Index("ix_activity_user_date", "user_id", "activity_date"),
        db.Index("ix_activity_user_category_date", "user_id", "category", "activity_date"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id", ondelete="CASCADE"),
        nullable=False,
    )
    category = db.Column(db.String(40), nullable=False)
    activity_type = db.Column(db.String(80), nullable=False)
    input_quantity = db.Column(db.Numeric(50, 28), nullable=False)
    input_unit = db.Column(db.String(32), nullable=False)
    activity_date = db.Column(db.Date, nullable=False)
    emissions_kg_co2e = db.Column(db.Numeric(50, 28), nullable=False)
    gas_coverage = db.Column(db.Text, nullable=False)
    calculation_boundary = db.Column(db.Text, nullable=False)
    emissions_basis = db.Column(db.String(32), nullable=False)
    emission_factor_id = db.Column(db.String(120), nullable=True)
    factor_value = db.Column(db.Numeric(50, 28), nullable=True)
    factor_unit = db.Column(db.String(64), nullable=True)
    factor_version = db.Column(db.String(80), nullable=True)
    source_provenance = db.Column(db.Text, nullable=False)
    calculation_provenance = db.Column(db.Text, nullable=False)
    is_international_proxy = db.Column(db.Boolean, nullable=False, default=False)
    geographic_applicability = db.Column(db.String(2), nullable=True)
    target_country = db.Column(db.String(2), nullable=False)
    idempotency_key = db.Column(db.String(128), nullable=False)
    request_hash = db.Column(db.String(64), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    def to_dict(self):
        return {
            "id": self.id,
            "category": self.category,
            "activity_type": self.activity_type,
            "input_quantity": _decimal_text(self.input_quantity),
            "input_unit": self.input_unit,
            "activity_date": self.activity_date.isoformat(),
            "emissions_kg_co2e": float(self.emissions_kg_co2e),
            "unit": "kg CO2e",
            "gas_coverage": self.gas_coverage,
            "calculation_boundary": self.calculation_boundary,
            "emissions_basis": self.emissions_basis,
            "emission_factor": (
                {
                    "factor_id": self.emission_factor_id,
                    "value": _decimal_text(self.factor_value),
                    "unit": self.factor_unit,
                    "version": self.factor_version,
                    "geographic_applicability": self.geographic_applicability,
                }
                if self.emission_factor_id
                else None
            ),
            "target_country": self.target_country,
            "is_international_proxy": self.is_international_proxy,
            "source_provenance": _json_value(self.source_provenance),
            "calculation_provenance": _json_value(self.calculation_provenance),
            "created_at": _utc_iso(self.created_at),
            "updated_at": _utc_iso(self.updated_at),
        }


class FootprintEstimate(db.Model):
    __tablename__ = "footprint_estimate"
    __table_args__ = (
        db.CheckConstraint(
            "total_kg_co2e >= 0",
            name="ck_estimate_emissions_nonnegative",
        ),
        db.CheckConstraint(
            "basis = 'annualized_estimate'",
            name="ck_estimate_annualized_basis",
        ),
        db.Index("ix_estimate_user_created", "user_id", "created_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id", ondelete="CASCADE"),
        nullable=False,
    )
    target_country = db.Column(db.String(2), nullable=False)
    basis = db.Column(
        db.String(32),
        nullable=False,
        default="annualized_estimate",
    )
    total_kg_co2e = db.Column(db.Numeric(50, 28), nullable=False)
    category_totals = db.Column(db.Text, nullable=False)
    calculation_provenance = db.Column(db.Text, nullable=False)
    proxy_used = db.Column(db.Boolean, nullable=False, default=False)
    coverage_notice = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)

    def to_dict(self):
        category_totals = _json_value(self.category_totals)
        calculation_provenance = _json_value(self.calculation_provenance)
        return {
            "id": self.id,
            "target_country": self.target_country,
            "basis": self.basis,
            "total_kg_co2e_per_year": float(self.total_kg_co2e),
            "unit": "kg CO2e/year",
            "category_totals_kg_co2e_per_year": {
                category: float(value)
                for category, value in category_totals.items()
            },
            "proxy_used": self.proxy_used,
            "coverage_notice": self.coverage_notice,
            "coverage": calculation_provenance.get("coverage", {}),
            "calculation_provenance": calculation_provenance,
            "created_at": _utc_iso(self.created_at),
        }