"""E2E tests simulating @rlt_test_checker_bot validation."""

import pytest
from datetime import date
from unittest.mock import AsyncMock, MagicMock

from src.nl_engine.parser import parse_with_regex, QueryParams
from src.db.repository import VideoRepository
from src.bot.handlers import execute_intent, handle_message
from src.core.exceptions import NLProcessingError


class TestCheckerBotCases:
    """Test cases matching @rlt_test_checker_bot expected behavior."""

    @pytest.mark.asyncio
    async def test_total_videos_count(self):
        """
        Query: 'Сколько всего видео есть в системе?'
        Expected: Single integer result
        """
        # Parse query
        text = "Сколько всего видео есть в системе?"
        params = parse_with_regex(text)
        assert params is not None
        assert params.intent == "count_videos_total"

        # Mock repository
        mock_pool = MagicMock()
        mock_conn = AsyncMock()
        mock_conn.fetchval = AsyncMock(return_value=150)
        mock_pool.acquire.return_value.__aenter__.return_value = mock_conn

        repo = VideoRepository(mock_pool)
        result = await execute_intent(params, repo)

        assert isinstance(result, int)
        assert result == 150

    @pytest.mark.asyncio
    async def test_videos_by_creator_date_range(self):
        """
        Query: 'Сколько видео у креатора с id aca1061a9d324ecf8c3fa2bb32d7be63
                вышло с 1 ноября 2025 по 5 ноября 2025 включительно?'
        Expected: Single integer result
        """
        text = (
            "Сколько видео у креатора с id aca1061a9d324ecf8c3fa2bb32d7be63 "
            "вышло с 1 ноября 2025 по 5 ноября 2025 включительно?"
        )
        params = parse_with_regex(text)
        assert params is not None
        assert params.intent == "count_videos_by_creator_date"
        assert params.creator_id == "aca1061a9d324ecf8c3fa2bb32d7be63"
        assert params.date_from == date(2025, 11, 1)
        assert params.date_to == date(2025, 11, 5)

        # Mock repository
        mock_pool = MagicMock()
        mock_conn = AsyncMock()
        mock_conn.fetchval = AsyncMock(return_value=3)
        mock_pool.acquire.return_value.__aenter__.return_value = mock_conn

        repo = VideoRepository(mock_pool)
        result = await execute_intent(params, repo)

        assert isinstance(result, int)
        assert result == 3

    @pytest.mark.asyncio
    async def test_videos_by_views_threshold(self):
        """
        Query: 'Сколько видео набрало больше 100 000 просмотров за всё время?'
        Expected: Single integer result
        """
        text = "Сколько видео набрало больше 100 000 просмотров за всё время?"
        params = parse_with_regex(text)
        assert params is not None
        assert params.intent == "count_videos_by_views"
        assert params.views_threshold == 100000

        # Mock repository
        mock_pool = MagicMock()
        mock_conn = AsyncMock()
        mock_conn.fetchval = AsyncMock(return_value=25)
        mock_pool.acquire.return_value.__aenter__.return_value = mock_conn

        repo = VideoRepository(mock_pool)
        result = await execute_intent(params, repo)

        assert isinstance(result, int)
        assert result == 25

    @pytest.mark.asyncio
    async def test_sum_delta_views_by_date(self):
        """
        Query: 'На сколько просмотров в сумме выросли все видео 28 ноября 2025?'
        Expected: Single integer result
        """
        text = "На сколько просмотров в сумме выросли все видео 28 ноября 2025?"
        params = parse_with_regex(text)
        assert params is not None
        assert params.intent == "sum_delta_by_date"
        assert params.metric == "views"
        assert params.date == date(2025, 11, 28)

        # Mock repository
        mock_pool = MagicMock()
        mock_conn = AsyncMock()
        mock_conn.fetchval = AsyncMock(return_value=15420)
        mock_pool.acquire.return_value.__aenter__.return_value = mock_conn

        repo = VideoRepository(mock_pool)
        result = await execute_intent(params, repo)

        assert isinstance(result, int)
        assert result == 15420

    @pytest.mark.asyncio
    async def test_count_distinct_active_videos(self):
        """
        Query: 'Сколько разных видео получали новые просмотры 27 ноября 2025?'
        Expected: Single integer result
        """
        text = "Сколько разных видео получали новые просмотры 27 ноября 2025?"
        params = parse_with_regex(text)
        assert params is not None
        assert params.intent == "count_distinct_active"
        assert params.metric == "views"
        assert params.date == date(2025, 11, 27)

        # Mock repository
        mock_pool = MagicMock()
        mock_conn = AsyncMock()
        mock_conn.fetchval = AsyncMock(return_value=42)
        mock_pool.acquire.return_value.__aenter__.return_value = mock_conn

        repo = VideoRepository(mock_pool)
        result = await execute_intent(params, repo)

        assert isinstance(result, int)
        assert result == 42


class TestEdgeCases:
    """Test edge cases and error handling."""

    def test_unknown_intent_returns_none(self):
        """Test that unknown intent returns None from regex parser."""
        text = "Какой сегодня день недели?"
        result = parse_with_regex(text)
        assert result is None

    @pytest.mark.asyncio
    async def test_missing_params_raises_error(self):
        """Test that missing required parameters raises NLProcessingError."""
        params = QueryParams(
            intent="count_videos_by_creator_date",
            # Missing creator_id, date_from, date_to
        )

        mock_pool = MagicMock()
        repo = VideoRepository(mock_pool)

        with pytest.raises(NLProcessingError):
            await execute_intent(params, repo)

    def test_metric_variations(self):
        """Test different metric name variations."""
        test_cases = [
            ("На сколько просмотров в сумме...", "views"),
            ("На сколько лайков в сумме...", "likes"),
            ("На сколько комментариев в сумме...", "comments"),
            ("На сколько жалоб в сумме...", "reports"),
        ]

        for text_template, expected_metric in test_cases:
            params = parse_with_regex(text_template)
            assert params is not None
            assert params.metric == expected_metric
