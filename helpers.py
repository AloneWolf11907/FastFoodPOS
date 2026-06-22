"""
utils/helpers.py
================
Small reusable utilities: currency & date formatting, input validators.
"""
from __future__ import annotations

from datetime import datetime, date
from typing import Union

from config import CURRENCY_DECIMALS, CURRENCY_SYMBOL


def format_money(amount: Union[int, float, None]) -> str:
    """Format a number as currency, e.g. 350 -> 'Rs. 350'."""
    if amount is None:
        amount = 0
    if CURRENCY_DECIMALS == 0:
        return f"{CURRENCY_SYMBOL} {int(round(amount)):,}"
    return f"{CURRENCY_SYMBOL} {amount:,.{CURRENCY_DECIMALS}f}"


def format_money_plain(amount: Union[int, float, None]) -> str:
    """Money without the currency symbol, e.g. 350 -> '350'."""
    if amount is None:
        amount = 0
    if CURRENCY_DECIMALS == 0:
        return f"{int(round(amount)):,}"
    return f"{amount:,.{CURRENCY_DECIMALS}f}"


def format_datetime(iso_str: str) -> str:
    """'2026-06-22T14:35:21' -> '22 Jun 2026, 02:35 PM'."""
    try:
        dt = datetime.fromisoformat(iso_str)
        return dt.strftime("%d %b %Y, %I:%M %p")
    except (ValueError, TypeError):
        return iso_str or "-"


def format_date(d: Union[date, str]) -> str:
    """date or ISO string -> '22 Jun 2026'."""
    if isinstance(d, str):
        try:
            d = date.fromisoformat(d)
        except ValueError:
            return d
    return d.strftime("%d %b %Y")


# ---- input validators ---------------------------------------------
def is_valid_price(value: str) -> bool:
    """True if value parses to a non-negative number."""
    try:
        v = float(value)
        return v >= 0
    except (ValueError, TypeError):
        return False


def is_valid_quantity(value: str) -> bool:
    """True if value parses to a positive integer."""
    try:
        v = int(value)
        return v > 0
    except (ValueError, TypeError):
        return False


def is_non_empty_str(value: str) -> bool:
    return bool(value and value.strip())
