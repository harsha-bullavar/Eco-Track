from decimal import Decimal


def calculate(activity, factor):
    emissions = activity.amount * factor.factor_value
    if activity.activity_type == "average_petrol_car":
        emissions /= Decimal(activity.occupants)
    return emissions
