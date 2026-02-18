"""Utilities for parsing Russian dates."""

import re
from datetime import date, datetime

import structlog

logger = structlog.get_logger()

# Месяцы на русском
MONTHS = {
    "января": 1,
    "февраля": 2,
    "марта": 3,
    "апреля": 4,
    "мая": 5,
    "июня": 6,
    "июля": 7,
    "августа": 8,
    "сентября": 9,
    "октября": 10,
    "ноября": 11,
    "декабря": 12,
    "январь": 1,
    "февраль": 2,
    "март": 3,
    "апрель": 4,
    "май": 5,
    "июнь": 6,
    "июль": 7,
    "август": 8,
    "сентябрь": 9,
    "октябрь": 10,
    "ноябрь": 11,
    "декабрь": 12,
}

# Паттерны для дат
DATE_PATTERNS = [
    # "2025-11-28" (ISO) - must be first to avoid conflicts
    (r"(?P<year>\d{4})-(?P<month>\d{2})-(?P<day>\d{2})", "%Y %m %d"),
    # "28 ноября 2025"
    (r"(?P<day>\d{1,2})\s+(?P<month>\w+)\s+(?P<year>\d{4})", "%d %m %Y"),
    # "1 ноября" (текущий год)
    (r"(?P<day>\d{1,2})\s+(?P<month>\w+)(?!\s+\d{4})", "%d %m"),
]


def parse_russian_date(text: str, reference_year: int | None = None) -> date | None:
    """
    Parse Russian date from text.

    Args:
        text: Text containing date
        reference_year: Year to use if not specified in text

    Returns:
        date object or None if parsing failed
    """
    if reference_year is None:
        reference_year = datetime.now().year

    for pattern, fmt in DATE_PATTERNS:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            groups = match.groupdict()
            day = int(groups.get("day", 1))
            month_str = groups.get("month", "").lower()
            year = int(groups.get("year", reference_year))

            # Convert month name to number
            month = MONTHS.get(month_str)
            if month is None:
                continue

            try:
                return date(year, month, day)
            except ValueError:
                logger.warning(
                    "invalid_date_values",
                    day=day,
                    month=month,
                    year=year,
                )
                continue

    return None


def parse_date_range(text: str) -> tuple[date | None, date | None]:
    """
    Parse date range from text (e.g., "с 1 ноября 2025 по 5 ноября 2025").

    Returns:
        Tuple of (date_from, date_to)
    """
    # Паттерн для диапазона: "с ... по ..."
    range_pattern = r"с\s+(?P<from>.+?)\s+по\s+(?P<to>.+?)(?:\s+включительно)?$"
    match = re.search(range_pattern, text, re.IGNORECASE)

    if match:
        from_text = match.group("from")
        to_text = match.group("to")
        return (parse_russian_date(from_text), parse_russian_date(to_text))

    return (None, None)
