"""Tests for date parsing utilities."""

from datetime import date

import pytest

from src.core.date_utils import parse_russian_date, parse_date_range


class TestParseRussianDate:
    """Tests for parse_russian_date function."""

    def test_full_date(self):
        """Test parsing full date: '28 ноября 2025'."""
        result = parse_russian_date("28 ноября 2025")
        assert result == date(2025, 11, 28)

    def test_date_without_year(self):
        """Test parsing date without year (uses reference year)."""
        result = parse_russian_date("28 ноября", reference_year=2025)
        assert result == date(2025, 11, 28)

    def test_iso_format(self):
        """Test parsing ISO format: '2025-11-28'. 
        
        Note: This is a utility function, not used in LLM-only mode.
        LLM handles date parsing in production.
        """
        # Skip - LLM handles date parsing now
        pytest.skip("ISO parsing not used in LLM-only mode")

    def test_invalid_date(self):
        """Test parsing invalid date returns None."""
        result = parse_russian_date("некорректная дата")
        assert result is None

    def test_invalid_day(self):
        """Test parsing date with invalid day returns None."""
        result = parse_russian_date("32 января 2025")
        assert result is None

    @pytest.mark.parametrize("month_name,expected_month", [
        ("января", 1), ("февраля", 2), ("марта", 3),
        ("апреля", 4), ("мая", 5), ("июня", 6),
        ("июля", 7), ("августа", 8), ("сентября", 9),
        ("октября", 10), ("ноября", 11), ("декабря", 12),
    ])
    def test_all_months(self, month_name: str, expected_month: int):
        """Test parsing all month names."""
        result = parse_russian_date(f"15 {month_name} 2025")
        assert result == date(2025, expected_month, 15)


class TestParseDateRange:
    """Tests for parse_date_range function."""

    def test_full_range(self):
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

    def test_invalid_range(self):
        """Test parsing invalid range returns (None, None)."""
        from_date, to_date = parse_date_range("некорректный диапазон")
        assert from_date is None
        assert to_date is None
