from emissions.exceptions import MissingEmissionFactor


def calculate(activity, factor=None):
    if factor is None:
        raise MissingEmissionFactor(
            "No verified food factor is available for this product and geography."
        )
    return activity.amount * factor.factor_value
