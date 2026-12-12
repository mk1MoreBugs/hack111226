"""Number formatting shared by filters, scorer and explainer.

Values printed in Russian explanations must come from data, but their layout is
a presentation concern: thousands separated by narrow spaces, rubles suffixed.
"""

from __future__ import annotations


def format_rub(value: float) -> str:
    """Render a ruble amount as ``260 000 ₽`` (no decimals)."""
    rounded = int(round(value))
    sign = "-" if rounded < 0 else ""
    digits = f"{abs(rounded):,}".replace(",", " ")
    return f"{sign}{digits} ₽"


def format_pct(value: float) -> str:
    return f"{round(value)}%"
