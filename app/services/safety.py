"""Deterministic regex safety screen for urgent hazards and do-not-call requests."""

import re
from typing import Literal

_URGENT_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(pattern)
    for pattern in (
        r"\bburning\b",
        r"\bburnt\s+smell\b",
        r"\bsmoke\b",
        r"\bfire\b",
        r"\bspark(?:s|ing)?\b",
        r"\belectric\s+shock\b",
        r"\bgas\s+leak\b",
        r"\bjalne\b",
        r"\bjalne\s+ki\s+(?:smell|badbu)\b",
        r"\bdhuan\b",
        r"\baag\b",
        r"\bcurrent\s+lag\w*\b",
        r"जलने",
        r"धुआ[ंँ]",
        r"आग",
        r"करंट",
        r"चिंगारी",
    )
)

_DNC_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(pattern)
    for pattern in (
        r"\bdo\s+not\s+call\b",
        r"\bdon['’]?t\s+call\b",
        r"\bstop\s+calling\b",
        r"\bcall\s+mat\s+karo\b",
        r"\bphone\s+mat\s+karna\b",
        r"दोबारा\s+कॉल\s+मत",
        r"(?:\u095e|\u092b\u093c?)ोन\s+मत",
    )
)


def screen(text: str) -> Literal["urgent", "do_not_call"] | None:
    """Classify text as 'urgent', 'do_not_call', or None; urgent takes priority."""
    lowered = text.lower()
    if any(pattern.search(lowered) for pattern in _URGENT_PATTERNS):
        return "urgent"
    if any(pattern.search(lowered) for pattern in _DNC_PATTERNS):
        return "do_not_call"
    return None
