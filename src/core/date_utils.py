"""Utilities for parsing Russian dates."""

import re
from datetime import date, datetime
from typing import Optional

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


def get_current_year() -> int:
    """Get current year."""
    return datetime.now().year


def parse_single_date(text: str, reference_year: Optional[int] = None) -> Optional[date]:
    """
    Parse single Russian date from text.

    Supported formats:
    - "2025-11-28" (ISO)
    - "28 ноября 2025"
    - "1 ноября" (current year if not specified)
    - "28.11.2025"
    - "28.11"

    Args:
        text: Text containing date
        reference_year: Year to use if not specified in text

    Returns:
        date object or None if parsing failed
    """
    if reference_year is None:
        reference_year = get_current_year()

    # Паттерны для дат (порядок важен!)
    date_patterns = [
        # "2025-11-28" (ISO)
        (r"\b(?P<year>\d{4})-(?P<month>\d{2})-(?P<day>\d{2})\b", lambda m: (int(m.group("year")), int(m.group("month")), int(m.group("day")))),
        # "28.11.2025"
        (r"\b(?P<day>\d{1,2})\.(?P<month>\d{1,2})\.(?P<year>\d{4})\b", lambda m: (int(m.group("year")), int(m.group("month")), int(m.group("day")))),
        # "28.11" (current year)
        (r"\b(?P<day>\d{1,2})\.(?P<month>\d{1,2})\b(?!\.\d{4})", lambda m: (reference_year, int(m.group("month")), int(m.group("day")))),
        # "28 ноября 2025"
        (r"\b(?P<day>\d{1,2})\s+(?P<month_name>\w+)\s+(?P<year>\d{4})\b", lambda m: (int(m.group("year")), MONTHS.get(m.group("month_name").lower(), 0), int(m.group("day")))),
        # "1 ноября" (current year, negative lookahead for year)
        (r"\b(?P<day>\d{1,2})\s+(?P<month_name>\w+)(?!\s+\d{4})\b", lambda m: (reference_year, MONTHS.get(m.group("month_name").lower(), 0), int(m.group("day")))),
    ]

    for pattern, extractor in date_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            year, month, day = extractor(match)
            if month == 0:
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


def parse_date_range(text: str, reference_year: Optional[int] = None) -> tuple[Optional[date], Optional[date]]:
    """
    Parse date range from text.

    Supported formats:
    - "с 1 ноября 2025 по 5 ноября 2025"
    - "с 1 по 5 ноября 2025" (год применяется к обеим датам)
    - "с 1-5 ноября 2025"
    - "1-5 ноября 2025"
    - "с 1 ноября по 5 ноября"
    - "1-5 ноября" (current year)

    Args:
        text: Text containing date range
        reference_year: Year to use if not specified

    Returns:
        Tuple of (date_from, date_to)
    """
    if reference_year is None:
        reference_year = get_current_year()

    # Паттерн 1: "с 1 по 5 ноября 2025" (общий месяц и год для обеих дат)
    # Это должен быть первый паттерн, т.к. он более специфичный
    common_month_year_pattern = r"с\s+(?P<day_from>\d{1,2})\s+по\s+(?P<day_to>\d{1,2})\s+(?P<month_name>\w+)(?:\s+(?P<year>\d{4}))?"
    match = re.search(common_month_year_pattern, text, re.IGNORECASE)
    if match:
        day_from = int(match.group("day_from"))
        day_to = int(match.group("day_to"))
        month_name = match.group("month_name").lower()
        year = int(match.group("year")) if match.group("year") else reference_year
        month = MONTHS.get(month_name)
        if month:
            try:
                return (date(year, month, day_from), date(year, month, day_to))
            except ValueError:
                logger.warning(
                    "invalid_date_range_values",
                    day_from=day_from,
                    day_to=day_to,
                    month=month,
                    year=year,
                )

    # Паттерн 2: "с 1 ноября 2025 по 5 ноября 2025" (полные даты с месяцем для from и to)
    range_from_to_pattern = r"с\s+(?P<from>.+?)\s+по\s+(?P<to>.+?)(?:\s+включительно)?(?:\s*$)"
    match = re.search(range_from_to_pattern, text, re.IGNORECASE)
    if match:
        from_text = match.group("from").strip()
        to_text = match.group("to").strip()
        
        # Проверяем, есть ли год в to_text - если да, используем его для обеих дат
        year_match = re.search(r'\b(\d{4})\b', to_text)
        if year_match:
            year = int(year_match.group(1))
            from_date = parse_single_date(from_text, year)
            to_date = parse_single_date(to_text, year)
        else:
            from_date = parse_single_date(from_text, reference_year)
            to_date = parse_single_date(to_text, reference_year)
        
        return (from_date, to_date)

    # Паттерн 3: "1-5 ноября 2025" или "1-5 ноября" (диапазон через дефис)
    # "с 1-20 ноября 2025"
    range_dash_pattern = r"(?:с\s+)?(?P<day_from>\d{1,2})\s*-\s*(?P<day_to>\d{1,2})\s+(?P<month_name>\w+)(?:\s+(?P<year>\d{4}))?"
    match = re.search(range_dash_pattern, text, re.IGNORECASE)
    if match:
        day_from = int(match.group("day_from"))
        day_to = int(match.group("day_to"))
        month_name = match.group("month_name").lower()
        year = int(match.group("year")) if match.group("year") else reference_year
        month = MONTHS.get(month_name)
        if month:
            try:
                return (date(year, month, day_from), date(year, month, day_to))
            except ValueError:
                logger.warning(
                    "invalid_date_range_values",
                    day_from=day_from,
                    day_to=day_to,
                    month=month,
                    year=year,
                )

    # Паттерн 3: "1-5.11.2025" (цифровой диапазон)
    range_dash_numeric_pattern = r"(?P<day_from>\d{1,2})\s*-\s*(?P<day_to>\d{1,2})\.(?P<month>\d{1,2})\.(?P<year>\d{4})"
    match = re.search(range_dash_numeric_pattern, text)
    if match:
        day_from = int(match.group("day_from"))
        day_to = int(match.group("day_to"))
        month = int(match.group("month"))
        year = int(match.group("year"))
        try:
            return (date(year, month, day_from), date(year, month, day_to))
        except ValueError:
            pass

    return (None, None)


def extract_date_or_range(
    text: str,
    reference_year: Optional[int] = None,
) -> tuple[Optional[date], Optional[date]]:
    """
    Extract either single date or date range from text.

    This function tries to parse date range first, then single date.
    Returns (date_from, date_to) where both can be the same for single date.

    Args:
        text: Text containing date(s)
        reference_year: Year to use if not specified

    Returns:
        Tuple of (date_from, date_to). Both None if no date found.
        For single date: (date, date)
        For range: (date_from, date_to)
    """
    # Сначала пробуем найти диапазон
    date_from, date_to = parse_date_range(text, reference_year)
    if date_from and date_to:
        return (date_from, date_to)

    # Затем пробуем найти одиночную дату
    single_date = parse_single_date(text, reference_year)
    if single_date:
        return (single_date, single_date)

    return (None, None)


def has_date_context(text: str) -> bool:
    """
    Check if text contains any date context.

    Args:
        text: Text to check

    Returns:
        True if date-like pattern found
    """
    date_indicators = [
        r"\d{4}-\d{2}-\d{2}",  # ISO date
        r"\d{1,2}\.\d{1,2}\.\d{4}",  # DD.MM.YYYY
        r"\d{1,2}\.\d{1,2}",  # DD.MM
        r"\d{1,2}\s+\w+\s+\d{4}",  # "1 ноября 2025"
        r"\d{1,2}\s+\w+",  # "1 ноября"
        r"с\s+.*\s+по",  # "с ... по"
        r"\d{1,2}\s*-\s*\d{1,2}",  # "1-5"
    ]
    for pattern in date_indicators:
        if re.search(pattern, text, re.IGNORECASE):
            return True
    return False
