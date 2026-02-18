"""Tests for date parsing utilities."""

from datetime import date

import pytest

from src.core.date_utils import (
    extract_date_or_range,
    get_current_year,
    has_date_context,
    parse_date_range,
    parse_single_date,
)


class TestGetCurrentYear:
    """Tests for get_current_year function."""

    def test_returns_current_year(self):
        """Test that get_current_year returns actual current year."""
        from datetime import datetime
        expected = datetime.now().year
        assert get_current_year() == expected


class TestParseSingleDate:
    """Tests for parse_single_date function."""

    def test_full_date_russian_format(self):
        """Test parsing full date: '28 ноября 2025'."""
        result = parse_single_date("28 ноября 2025")
        assert result == date(2025, 11, 28)

    def test_date_without_year_uses_reference(self):
        """Test parsing date without year (uses reference year)."""
        result = parse_single_date("28 ноября", reference_year=2025)
        assert result == date(2025, 11, 28)

    def test_date_without_year_uses_current_year(self):
        """Test parsing date without year uses current year."""
        current_year = get_current_year()
        result = parse_single_date("28 ноября")
        assert result == date(current_year, 11, 28)

    def test_iso_format(self):
        """Test parsing ISO format: '2025-11-28'."""
        result = parse_single_date("2025-11-28")
        assert result == date(2025, 11, 28)

    def test_numeric_format_ddmmyyyy(self):
        """Test parsing numeric format: '28.11.2025'."""
        result = parse_single_date("28.11.2025")
        assert result == date(2025, 11, 28)

    def test_numeric_format_ddmm(self):
        """Test parsing numeric format without year: '28.11'."""
        current_year = get_current_year()
        result = parse_single_date("28.11")
        assert result == date(current_year, 11, 28)

    def test_invalid_date(self):
        """Test parsing invalid date returns None."""
        result = parse_single_date("некорректная дата")
        assert result is None

    def test_invalid_day(self):
        """Test parsing date with invalid day returns None."""
        result = parse_single_date("32 января 2025")
        assert result is None

    @pytest.mark.parametrize("month_name,expected_month", [
        ("января", 1), ("февраля", 2), ("марта", 3),
        ("апреля", 4), ("мая", 5), ("июня", 6),
        ("июля", 7), ("августа", 8), ("сентября", 9),
        ("октября", 10), ("ноября", 11), ("декабря", 12),
        ("январь", 1), ("февраль", 2), ("март", 3),
        ("апрель", 4), ("май", 5), ("июнь", 6),
        ("июль", 7), ("август", 8), ("сентябрь", 9),
        ("октябрь", 10), ("ноябрь", 11), ("декабрь", 12),
    ])
    def test_all_months(self, month_name: str, expected_month: int):
        """Test parsing all month names (both genitive and nominative)."""
        result = parse_single_date(f"15 {month_name} 2025")
        assert result == date(2025, expected_month, 15)


class TestParseDateRange:
    """Tests for parse_date_range function."""

    def test_full_range_with_from_to(self):
        """Test parsing full date range: 'с 1 ноября 2025 по 5 ноября 2025'."""
        from_date, to_date = parse_date_range("с 1 ноября 2025 по 5 ноября 2025")
        assert from_date == date(2025, 11, 1)
        assert to_date == date(2025, 11, 5)

    def test_range_with_inclusive(self):
        """Test parsing range with 'включительно'."""
        from_date, to_date = parse_date_range(
            "с 1 ноября 2025 по 5 ноября 2025 включительно"
        )
        assert from_date == date(2025, 11, 1)
        assert to_date == date(2025, 11, 5)

    def test_range_without_year(self):
        """Test parsing range without year (uses current year)."""
        current_year = get_current_year()
        from_date, to_date = parse_date_range("с 1 ноября по 5 ноября")
        assert from_date == date(current_year, 11, 1)
        assert to_date == date(current_year, 11, 5)

    def test_dash_range_with_year(self):
        """Test parsing dash range: '1-5 ноября 2025'."""
        from_date, to_date = parse_date_range("1-5 ноября 2025")
        assert from_date == date(2025, 11, 1)
        assert to_date == date(2025, 11, 5)

    def test_dash_range_without_year(self):
        """Test parsing dash range without year."""
        current_year = get_current_year()
        from_date, to_date = parse_date_range("1-5 ноября")
        assert from_date == date(current_year, 11, 1)
        assert to_date == date(current_year, 11, 5)

    def test_dash_range_with_s_prefix(self):
        """Test parsing dash range with 'с' prefix: 'с 1-20 ноября 2025'."""
        from_date, to_date = parse_date_range("с 1-20 ноября 2025")
        assert from_date == date(2025, 11, 1)
        assert to_date == date(2025, 11, 20)

    def test_numeric_dash_range(self):
        """Test parsing numeric dash range: '1-5.11.2025'."""
        from_date, to_date = parse_date_range("1-5.11.2025")
        assert from_date == date(2025, 11, 1)
        assert to_date == date(2025, 11, 5)

    def test_invalid_range(self):
        """Test parsing invalid range returns (None, None)."""
        from_date, to_date = parse_date_range("некорректный диапазон")
        assert from_date is None
        assert to_date is None


class TestExtractDateOrRange:
    """Tests for extract_date_or_range function."""

    def test_single_date_extraction(self):
        """Test extracting single date from text."""
        date_from, date_to = extract_date_or_range("28 ноября 2025")
        assert date_from == date(2025, 11, 28)
        assert date_to == date(2025, 11, 28)

    def test_range_extraction(self):
        """Test extracting date range from text."""
        date_from, date_to = extract_date_or_range("с 1 ноября по 5 ноября 2025")
        assert date_from == date(2025, 11, 1)
        assert date_to == date(2025, 11, 5)

    def test_dash_range_extraction(self):
        """Test extracting dash range from text."""
        date_from, date_to = extract_date_or_range("1-5 ноября 2025")
        assert date_from == date(2025, 11, 1)
        assert date_to == date(2025, 11, 5)

    def test_no_date_in_text(self):
        """Test when no date in text returns (None, None)."""
        date_from, date_to = extract_date_or_range("нет даты в тексте")
        assert date_from is None
        assert date_to is None


class TestHasDateContext:
    """Tests for has_date_context function."""

    @pytest.mark.parametrize("text", [
        "28 ноября 2025",
        "1-5 ноября",
        "с 1 по 5 ноября",
        "2025-11-28",
        "28.11.2025",
        "28.11",
        "1 ноября",
    ])
    def test_date_context_detected(self, text: str):
        """Test date context detection for various formats."""
        assert has_date_context(text) is True

    @pytest.mark.parametrize("text", [
        "сколько всего видео",
        "без даты в тексте",
        "просто текст",
    ])
    def test_date_context_not_detected(self, text: str):
        """Test when no date context is detected."""
        assert has_date_context(text) is False
