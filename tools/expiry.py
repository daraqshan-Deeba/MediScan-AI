"""Deterministic date parsing and expiry status calculation (FR-07)."""

from __future__ import annotations

import calendar
import re
from datetime import date
from typing import Optional

from dateutil import parser as dateutil_parser

from schemas.label import ExpiryStatusResult

MONTH_YEAR_NUMERIC_RE = re.compile(
    r"^\s*(?:EXP|EXPIRY|USE\s*BY|BEST\s*BEFORE|MFG|MFD)?[:.\s-]*"
    r"(?P<first>\d{1,4})\s*[/\-.\s]\s*(?P<second>\d{1,4})\s*$",
    re.IGNORECASE,
)


def parse_month_year(raw_date: Optional[str]) -> Optional[date]:
    """Parse printed medicine dates (YYYY-MM, MM/YYYY, MM-YY, AUG 2027, DD/MM/YYYY).

    For month-year-only medicine labels, returns the last day of that month,
    which matches standard pharmacy practice ('expires at the end of MM/YYYY').
    """
    if not raw_date:
        return None
    text = raw_date.strip()
    if not text or text.lower() in {"null", "none", "n/a", "unknown", "not visible on label"}:
        return None

    # Strip common prefixes like "EXP ", "EXPIRY:", etc.
    cleaned = re.sub(
        r"^(?:EXP\.?|EXPIRY|USE\s*BY|BEST\s*BEFORE|VALID\s*UNTIL|MFG\.?|MFD\.?)\s*[:.\-]?\s*",
        "",
        text,
        flags=re.IGNORECASE,
    ).strip()

    # Exact YYYY-MM or YYYY/MM
    m_iso = re.fullmatch(r"(\d{4})[/\-.](\d{1,2})", cleaned)
    if m_iso:
        year, month = int(m_iso.group(1)), int(m_iso.group(2))
        if 1 <= month <= 12 and 1990 <= year <= 2100:
            last_day = calendar.monthrange(year, month)[1]
            return date(year, month, last_day)

    # Numeric MM/YYYY or MM/YY or MM-YY
    m_num = MONTH_YEAR_NUMERIC_RE.match(cleaned)
    if m_num:
        a, b = int(m_num.group("first")), int(m_num.group("second"))
        # Case: MM/YYYY
        if 1 <= a <= 12 and 1990 <= b <= 2100:
            last_day = calendar.monthrange(b, a)[1]
            return date(b, a, last_day)
        # Case: MM/YY
        if 1 <= a <= 12 and 0 <= b <= 99:
            year = 2000 + b
            last_day = calendar.monthrange(year, a)[1]
            return date(year, a, last_day)

    # Full date ISO YYYY-MM-DD
    m_full_iso = re.fullmatch(r"(\d{4})[/\-.](\d{1,2})[/\-.](\d{1,2})", cleaned)
    if m_full_iso:
        year, month, day = map(int, m_full_iso.groups())
        try:
            return date(year, month, day)
        except ValueError:
            return None

    # Textual month formats like "AUG 2027", "Aug-27", "15 Aug 2027"
    try:
        # Check if a day is explicitly included
        has_day = bool(re.search(r"\b\d{1,2}\s+[A-Za-z]{3,9}\b|\b[A-Za-z]{3,9}\s+\d{1,2},", cleaned))
        parsed = dateutil_parser.parse(cleaned, dayfirst=True, fuzzy=True).date()
        if not (1990 <= parsed.year <= 2100):
            return None
        if not has_day:
            last_day = calendar.monthrange(parsed.year, parsed.month)[1]
            return date(parsed.year, parsed.month, last_day)
        return parsed
    except (ValueError, OverflowError):
        return None


def check_expiry(
    expiry_date_str: Optional[str],
    reference_date: Optional[date] = None,
) -> ExpiryStatusResult:
    """Deterministically evaluate expiry status against today's date (or reference_date)."""
    today = reference_date or date.today()
    parsed = parse_month_year(expiry_date_str)

    if parsed is None:
        return ExpiryStatusResult(
            status="Unknown",
            parsed_expiry=None,
            days_remaining=None,
            message="Expiry date is not visible or could not be reliably read on the label.",
            badge_color="grey",
        )

    days_remaining = (parsed - today).days
    formatted = parsed.strftime("%Y-%m-%d")

    if days_remaining < 0:
        return ExpiryStatusResult(
            status="Expired",
            parsed_expiry=formatted,
            days_remaining=days_remaining,
            message=(
                f"Expired on {parsed.strftime('%b %Y')} ({abs(days_remaining)} days ago). "
                "Do not use expired medicines; ask a pharmacist how to dispose of them safely."
            ),
            badge_color="red",
        )

    if days_remaining <= 30:
        return ExpiryStatusResult(
            status="Expiring within 30 days",
            parsed_expiry=formatted,
            days_remaining=days_remaining,
            message=f"Expiring soon ({parsed.strftime('%b %Y')}, {days_remaining} days left).",
            badge_color="amber",
        )

    months_approx = max(1, days_remaining // 30)
    return ExpiryStatusResult(
        status="Valid",
        parsed_expiry=formatted,
        days_remaining=days_remaining,
        message=f"Valid until {parsed.strftime('%b %Y')} (~{months_approx} months left).",
        badge_color="green",
    )
