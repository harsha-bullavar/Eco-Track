from dataclasses import dataclass
import re


_PERIODS = (
    (re.compile(r"\b(today|daily|day)\b"), "day"),
    (re.compile(r"\b(this week|weekly|week)\b"), "week"),
    (re.compile(r"\b(this month|monthly|month)\b"), "month"),
    (re.compile(r"\b(this year|yearly|annual|year)\b"), "year"),
)
_CATEGORY_TERMS = (
    (("transport", "travel", "car", "bus", "rail"), "transport"),
    (("electricity", "energy", "power"), "electricity"),
    (("lpg",), "lpg"),
    (("natural gas",), "natural_gas"),
    (("flight", "flying", "aviation"), "flight"),
    (("waste", "compost", "landfill"), "waste"),
    (("food", "diet", "meal"), "food"),
)
_VALID_CONTEXT_INTENTS = {"activity_summary", "recommendations"}


@dataclass(frozen=True)
class ChatIntent:
    name: str
    granularity: str | None = None
    category: str | None = None


def _period(message):
    for pattern, granularity in _PERIODS:
        if pattern.search(message):
            return granularity
    return None


def _category(message):
    for terms, category in _CATEGORY_TERMS:
        if any(re.search(r"\b" + re.escape(term) + r"\b", message) for term in terms):
            return category
    return None


def _is_follow_up(message):
    return bool(
        re.search(
            r"\b(what about|and|then|also|tell me more|more detail)\b",
            message,
        )
    )


def recognize_intent(message, context=None):
    """Classify a message into a supported, deterministic Eco Assistant intent."""
    if not isinstance(context, dict):
        context = {}
    normalized = re.sub(r"\s+", " ", message.lower()).strip()
    category = _category(normalized)
    granularity = _period(normalized)

    if re.fullmatch(r"(hi|hello|hey|howdy|greetings)[!. ]*", normalized):
        return ChatIntent("greeting")

    if re.search(
        r"\b(achieved|actual reduction|projected reduction|have i reduced|"
        r"how much (have i|did i) reduce)\b",
        normalized,
    ):
        return ChatIntent("reduction_status")

    if re.search(r"\b(annualized|annual estimate|dated activity|estimate|estimates)\b", normalized):
        return ChatIntent("activity_basis_explanation")

    if re.search(r"\b(factors?|source metadata|kg co2e|co2e|units?|formula|calculated|calculation)\b", normalized) or (
        "carbon footprint" in normalized and "my" not in normalized
    ):
        return ChatIntent("calculation_explanation", category=category)

    if (
        re.search(r"\b(highest|largest|most|top|biggest)\b", normalized)
        and re.search(r"\b(category|categories|emitting|emissions|footprint)\b", normalized)
    ) or re.search(r"\bwhich category\b", normalized):
        return ChatIntent("highest_category", granularity=granularity)

    summary_words = re.search(
        r"\b(my|logged|activity|activities|summary|total|emissions|emitted|emit|footprint|how much)\b",
        normalized,
    )
    is_action_request = re.search(
        r"\b(how can i|recommend|suggest|tips?|reduce|lower|improve)\b",
        normalized,
    )
    if summary_words and not is_action_request and (
        granularity is not None
        or re.search(r"\b(summary|how much|emitted|my emissions|my footprint)\b", normalized)
    ):
        return ChatIntent("activity_summary", granularity=granularity)

    if re.search(r"\b(recommend(?:ation)?s?|suggest(?:ion)?s?|tips?|reduce|lower|improve|actions?|goal|challenge)\b", normalized):
        return ChatIntent("recommendations", category=category)

    if category or re.search(r"\b(sustainability|environment|planet|climate)\b", normalized):
        return ChatIntent("sustainability_guidance", category=category)

    if (
        context
        and context.get("intent") in _VALID_CONTEXT_INTENTS
        and _is_follow_up(normalized)
    ):
        if context["intent"] == "activity_summary":
            return ChatIntent(
                "activity_summary",
                granularity=granularity or context.get("granularity") or "year",
            )
        return ChatIntent("recommendations", category=category)

    return ChatIntent("unsupported")
