import json
import math

from extensions import db
from calculator import calculate_total_footprint
from ml.recommend import get_personalized_recommendations
from models import FootprintRecord
from services.input_validation import validate_footprint_payload


def calculate_and_save_footprint(data, user_id=None):
    validated_data = validate_footprint_payload(data)
    footprint = calculate_total_footprint(validated_data)
    if not all(math.isfinite(value) for value in footprint.values()):
        raise ValueError("Input values exceed the supported calculation range.")
    recommendations = get_personalized_recommendations(footprint)

    record = FootprintRecord(
        travel_footprint=footprint["travel"],
        energy_footprint=footprint["energy"],
        food_footprint=footprint["food"],
        total_footprint=footprint["total"],
        recommendations=json.dumps(recommendations),
    )
    if user_id:
        record.user_id = user_id

    try:
        db.session.add(record)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return {
        "footprint": footprint,
        "recommendations": recommendations,
    }
