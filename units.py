#!/usr/bin/env python3
"""Bangladeshi unit parsing for MarketIQ.

1 crore = 10 million, 1 lakh = 0.1 million. Transcription between crore/lakh
and millions is the commonest error in this dataset, so parsing lives in one
tested place instead of being done by hand in a spreadsheet.
"""
import re

_TO_MN = {
    "crore": 10.0, "cr": 10.0,
    "lakh": 0.1, "lac": 0.1,
    "mn": 1.0, "million": 1.0, "m": 1.0,
    "bn": 1000.0, "billion": 1000.0,
    "thousand": 0.001, "k": 0.001,
}

_PATTERN = re.compile(
    r"^\s*(?P<qual>more than|over|about|approx\.?|approximately|~|>|≥)?\s*"
    r"(?P<num>[\d,]+(?:\.\d+)?)\s*(?P<unit>crore|lakh|lac|million|billion|thousand|mn|bn|cr|m|k)?\s*$",
    re.IGNORECASE,
)


def parse_with_qualifier(text):
    """Parse e.g. '8.39 crore', 'about 67 lakh', 'more than 7.93 crore'.

    Returns (value_in_millions, qualifier) where qualifier is one of
    'exact', 'floor' (more than / over / >), or 'approximate' (about / ~).
    A bare number with no unit is treated as already being in millions.
    Raises ValueError on anything unparseable -- never guesses.
    """
    if text is None:
        raise ValueError("cannot parse None")
    m = _PATTERN.match(str(text).strip())
    if not m:
        raise ValueError(f"unparseable quantity: {text!r}")
    number = float(m.group("num").replace(",", ""))
    unit = (m.group("unit") or "mn").lower()
    value_mn = number * _TO_MN[unit]
    qual = (m.group("qual") or "").lower()
    if qual in ("more than", "over", ">", "≥"):
        qualifier = "floor"
    elif qual in ("about", "approx", "approx.", "approximately", "~"):
        qualifier = "approximate"
    else:
        qualifier = "exact"
    return value_mn, qualifier


def parse_to_mn(text):
    """Value in millions only; see parse_with_qualifier."""
    return parse_with_qualifier(text)[0]
