from emissions.exceptions import MissingEmissionFactor


def calculate(activity, factor):
    if activity.origin_country == "GB" or activity.destination_country == "GB":
        raise MissingEmissionFactor(
            "The available flight proxy does not cover routes to or from the UK."
        )
    if factor.aviation_effects != activity.aviation_effects:
        raise MissingEmissionFactor(
            "The selected flight factor does not match aviation_effects."
        )
    return activity.amount * factor.factor_value
