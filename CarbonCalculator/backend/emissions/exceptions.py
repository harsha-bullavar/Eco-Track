class CalculationInputError(ValueError):
    """Raised when a calculation request does not match the supported schema."""


class MissingEmissionFactor(ValueError):
    """Raised when no verified factor applies to an activity and geography."""


class FactorDataError(RuntimeError):
    """Raised when the versioned factor dataset is invalid or incomplete."""

