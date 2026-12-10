from models import FootprintRecord
from ml.recommend import get_personalized_recommendations


def get_history(user_id):
    records = (
        FootprintRecord.query
        .filter_by(user_id=user_id)
        .order_by(FootprintRecord.created_at.asc())
        .all()
    )
    return [record.to_dict() for record in records]


def get_activities(user_id):
    records = (
        FootprintRecord.query
        .filter_by(user_id=user_id)
        .order_by(FootprintRecord.created_at.desc())
        .limit(20)
        .all()
    )
    return [{
        "id": record.id,
        "description": (
            f"Legacy annualized estimate: {record.total_footprint:.2f} "
            f"t CO2e/year (travel {record.travel_footprint:.2f} t)"
        ),
        "date": record.created_at.isoformat(),
    } for record in records]


def get_recommendations(user_id):
    latest = (
        FootprintRecord.query
        .filter_by(user_id=user_id)
        .order_by(FootprintRecord.created_at.desc())
        .first()
    )
    if latest:
        footprint = {
            "travel": latest.travel_footprint,
            "energy": latest.energy_footprint,
            "food": latest.food_footprint,
        }
        return get_personalized_recommendations(footprint)

    return get_personalized_recommendations({})


def get_stats(user_id):
    records = (
        FootprintRecord.query
        .filter_by(user_id=user_id)
        .order_by(FootprintRecord.created_at.asc())
        .all()
    )
    if not records:
        return {
            "current_score": 0,
            "unit": "t CO2e/year",
            "basis": "legacy_annualized_estimate",
            "record_count": 0,
            "activity_emissions_available": False,
        }

    last = records[-1].total_footprint
    return {
        "current_score": last,
        "unit": "t CO2e/year",
        "basis": "legacy_annualized_estimate",
        "record_count": len(records),
        "activity_emissions_available": False,
    }
