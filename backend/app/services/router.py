"""Question router: "list all X" questions go to the repo map, everything else to vector search."""

import logging
import re
from enum import StrEnum

logger = logging.getLogger(__name__)


class Route(StrEnum):
    SEARCH = "search"
    ENDPOINTS = "endpoints"
    DEPENDENCIES = "dependencies"
    STRUCTURE = "structure"


def _words(*alternatives: str) -> re.Pattern[str]:
    """Matches any alternative as whole words, case-insensitive ("api" doesn't match "rapid")."""
    return re.compile(r"\b(?:" + "|".join(alternatives) + r")\b", re.IGNORECASE)


_LISTING = ("list", "all", "every", "what are", "which", "show", "how many")

# Checked in order; the first rule whose patterns ALL match wins. No match -> SEARCH.
_RULES: list[tuple[Route, tuple[re.Pattern[str], ...]]] = [
    (Route.ENDPOINTS, (
        _words(r"end ?points?", r"routes?", r"apis?"),
        _words(*_LISTING),
    )),
    (Route.DEPENDENCIES, (
        _words(r"dependenc(?:y|ies)", r"packages?", r"librar(?:y|ies)", r"requirements?"),
        # Without a listing/usage word, "how does the payment library retry?" is a code question.
        _words(*_LISTING, "what", r"use[sd]?", "installed"),
    )),
    (Route.STRUCTURE, (
        _words("structure", r"folders?", r"director(?:y|ies)", "layout", "overview",
               "file tree", r"where (?:do|should) i start"),
    )),
]


def route(question: str) -> Route:
    chosen = Route.SEARCH
    for candidate, patterns in _RULES:
        if all(pattern.search(question) for pattern in patterns):
            chosen = candidate
            break
    # The question itself is not logged (user text can hold secrets; NFR-6).
    logger.info("question routed", extra={"route": chosen.value})
    return chosen
