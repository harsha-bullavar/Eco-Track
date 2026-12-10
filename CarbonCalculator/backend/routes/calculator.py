from flask import Blueprint, jsonify, request, session

from emissions.engine import calculate_footprint
from emissions.exceptions import CalculationInputError, MissingEmissionFactor
from emissions.factor_registry import FactorRegistry
from extensions import limiter
from services.footprint_service import calculate_and_save_footprint


calculator_bp = Blueprint("calculator", __name__)


@calculator_bp.route("/api/v2/factors", methods=["GET"])
@limiter.limit("60 per minute")
def handle_factor_catalog():
    return jsonify(FactorRegistry.public_catalog())


@calculator_bp.route("/api/calculate", methods=["POST"])
@limiter.limit("30 per minute")
def handle_calculation():
    try:
        result = calculate_and_save_footprint(
            request.get_json(silent=True),
            session.get("user_id"),
        )
    except ValueError as error:
        return jsonify({"success": False, "message": str(error)}), 400
    return jsonify({
        "success": True,
        "footprint": result["footprint"],
        "recommendations": result["recommendations"],
    })


@calculator_bp.route("/api/v2/calculate", methods=["POST"])
@limiter.limit("30 per minute")
def handle_v2_calculation():
    try:
        result = calculate_footprint(request.get_json(silent=True))
    except CalculationInputError as error:
        return jsonify({"success": False, "message": str(error)}), 400
    except MissingEmissionFactor as error:
        return jsonify({
            "success": False,
            "code": "emission_factor_unavailable",
            "message": str(error),
        }), 422
    return jsonify({"success": True, "result": result.to_dict()})
