from __future__ import annotations

import re
from typing import Optional


MATH_KEYWORDS = [
    r"\bderivative\b",
    r"\bintegral\b",
    r"\blimit\b",
    r"\bsolve\b",
    r"\bmatrix\b",
    r"\bdeterminant\b",
    r"\bprobability\b",
    r"\bstat(istics|istical)?\b",
    r"\bmean\b|\bmedian\b|\bmode\b|\bstdev\b",
    r"\bplot\b|\bgraph\b",
    r"\bsqrt\b|\bsquare\s+root\b",
    r"\bpi\b|\bτ\b|\be\b",
    r"\bfactor\b|\bsimplify\b|\bexpand\b",
    # geometry
    r"\barea\b|\bcircumference\b|\bperimeter\b|\bradius\b|\bdiameter\b|\bcircle\b|\btriangle\b|\brectangle\b|\bgeometry\b",
]

NUMERIC_PATTERN = re.compile(r"[-+]?\d*\.?\d+(e[-+]?\d+)?")


def should_use_wolfram(query: str) -> bool:
    text = query.lower()
    if any(re.search(pat, text) for pat in MATH_KEYWORDS):
        return True
    # If query contains expressions like 2+2, 3*sqrt(2), etc.
    if any(op in text for op in ["+", "-", "*", "/", "^"]):
        if NUMERIC_PATTERN.search(text):
            return True
    # Requests for precise facts/units often benefit
    if any(k in text for k in ["units", "convert", "distance", "population", "mass", "speed of light", "gdp"]):
        return True
    # Requests for numeric constants to N decimals
    if ("decimal" in text or "digits" in text) and NUMERIC_PATTERN.search(text):
        return True
    # Specific common natural language math questions
    if "area of a circle" in text:
        return True
    return False


