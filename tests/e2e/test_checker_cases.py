"""E2E tests simulating @rlt_test_checker_bot validation."""

import pytest
from datetime import date
from unittest.mock import AsyncMock, MagicMock

from src.nl_engine.parser import parse_query, QueryParams
from src.db.repository import VideoRepository
from src.bot.handlers import execute_intent
from src.core.exceptions import NLProcessingError


@pytest.fixture
def mock_llm_client():
    """Create mock LLM client."""
    return AsyncMock()


@pytest.mark.asyncio
async def test_total_videos_count(mock_llm_client):
    """
    Query: 'Сколько всего видео есть в системе?'
    Expected: Single integer result
    """
    mock_llm_client.extract_params = AsyncMock(return_value={
        "intent": "count_videos_total",
        "params": {},
        "confidence": 1.0,
    })

    # Parse query
    text = "Сколько всего видео есть в системе?"
    params = await parse_query(text, mock_llm_client)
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
async def test_videos_by_creator_date_range(mock_llm_client):
    """
    Query: 'Сколько видео у креатора с id ... вышло с 1 ноября 2025 по 5 ноября 2025?'
    Expected: Single integer result
    """
    mock_llm_client.extract_params = AsyncMock(return_value={
        "intent": "count_videos_by_creator_date",
        "params": {
            "creator_id": "aca1061a9d324ecf8c3fa2bb32d7be63",
            "date_from": "2025-11-01",
            "date_to": "2025-11-05",
        },
        "confidence": 0.95,
    })

    text = (
        "Сколько видео у креатора с id aca1061a9d324ecf8c3fa2bb32d7be63 "
        "вышло с 1 ноября 2025 по 5 ноября 2025 включительно?"
    )
    params = await parse_query(text, mock_llm_client)
    assert params.intent == "count_videos_by_creator_date"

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
async def test_videos_by_views_threshold(mock_llm_client):
    """
    Query: 'Сколько видео набрало больше 100 000 просмотров?'
    Expected: Single integer result
    """
    mock_llm_client.extract_params = AsyncMock(return_value={
        "intent": "count_videos_by_views",
        "params": {"views_threshold": 100000},
        "confidence": 0.92,
    })

    text = "Сколько видео набрало больше 100 000 просмотров за всё время?"
    params = await parse_query(text, mock_llm_client)
    assert params.intent == "count_videos_by_views"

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
async def test_sum_delta_views_by_date(mock_llm_client):
    """
    Query: 'На сколько просмотров в сумме выросли все видео 28 ноября 2025?'
    Expected: Single integer result
    """
    mock_llm_client.extract_params = AsyncMock(return_value={
        "intent": "sum_delta_by_date",
        "params": {"metric": "views", "date": "2025-11-28"},
        "confidence": 0.90,
    })

    text = "На сколько просмотров в сумме выросли все видео 28 ноября 2025?"
    params = await parse_query(text, mock_llm_client)
    assert params.intent == "sum_delta_by_date"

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
async def test_count_distinct_active_videos(mock_llm_client):
    """
    Query: 'Сколько разных видео получали новые просмотры 27 ноября 2025?'
    Expected: Single integer result
    """
    mock_llm_client.extract_params = AsyncMock(return_value={
        "intent": "count_distinct_active",
        "params": {"metric": "views", "date": "2025-11-27"},
        "confidence": 0.88,
    })

    text = "Сколько разных видео получали новые просмотры 27 ноября 2025?"
    params = await parse_query(text, mock_llm_client)
    assert params.intent == "count_distinct_active"

    # Mock repository
    mock_pool = MagicMock()
    mock_conn = AsyncMock()
    mock_conn.fetchval = AsyncMock(return_value=42)
    mock_pool.acquire.return_value.__aenter__.return_value = mock_conn

    repo = VideoRepository(mock_pool)
    result = await execute_intent(params, repo)

    assert isinstance(result, int)
    assert result == 42


@pytest.mark.asyncio
async def test_missing_params_raises_error(mock_llm_client):
    """Test that missing required parameters raises NLProcessingError."""
    mock_llm_client.extract_params = AsyncMock(return_value={
        "intent": "count_videos_by_creator_date",
        "params": {},  # Missing required params
        "confidence": 0.5,
    })

    text = "Сколько видео у креатора?"
    params = await parse_query(text, mock_llm_client)

    mock_pool = MagicMock()
    repo = VideoRepository(mock_pool)

    with pytest.raises(NLProcessingError):
        await execute_intent(params, repo)
