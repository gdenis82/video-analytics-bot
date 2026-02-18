"""Tests for natural language parser with LLM."""

import pytest
from datetime import date
from unittest.mock import AsyncMock

from src.nl_engine.parser import parse_query, QueryParams
from src.core.exceptions import NLProcessingError


@pytest.fixture
def mock_llm_client():
    """Create mock LLM client."""
    client = AsyncMock()
    return client


@pytest.mark.asyncio
async def test_count_videos_total(mock_llm_client):
    """Test: 'Сколько всего видео есть в системе?'"""
    mock_llm_client.extract_params = AsyncMock(return_value={
        "intent": "count_videos_total",
        "params": {},
        "confidence": 1.0,
    })

    text = "Сколько всего видео есть в системе?"
    result = await parse_query(text, mock_llm_client)

    assert result.intent == "count_videos_total"
    assert result.confidence == 1.0


@pytest.mark.asyncio
async def test_count_videos_by_creator_date(mock_llm_client):
    """Test: 'Сколько видео у креатора с id ... вышло с 1 ноября 2025 по 5 ноября 2025?'"""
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
    result = await parse_query(text, mock_llm_client)

    assert result.intent == "count_videos_by_creator_date"
    assert result.creator_id == "aca1061a9d324ecf8c3fa2bb32d7be63"
    assert result.date_from == date(2025, 11, 1)
    assert result.date_to == date(2025, 11, 5)


@pytest.mark.asyncio
async def test_count_videos_by_views(mock_llm_client):
    """Test: 'Сколько видео набрало больше 100 000 просмотров?'"""
    mock_llm_client.extract_params = AsyncMock(return_value={
        "intent": "count_videos_by_views",
        "params": {
            "views_threshold": 100000,
        },
        "confidence": 0.92,
    })

    text = "Сколько видео набрало больше 100 000 просмотров за всё время?"
    result = await parse_query(text, mock_llm_client)

    assert result.intent == "count_videos_by_views"
    assert result.views_threshold == 100000


@pytest.mark.asyncio
async def test_sum_delta_by_date(mock_llm_client):
    """Test: 'На сколько просмотров в сумме выросли все видео 28 ноября 2025?'"""
    mock_llm_client.extract_params = AsyncMock(return_value={
        "intent": "sum_delta_by_date",
        "params": {
            "metric": "views",
            "date": "2025-11-28",
        },
        "confidence": 0.90,
    })

    text = "На сколько просмотров в сумме выросли все видео 28 ноября 2025?"
    result = await parse_query(text, mock_llm_client)

    assert result.intent == "sum_delta_by_date"
    assert result.metric == "views"
    assert result.date == date(2025, 11, 28)


@pytest.mark.asyncio
async def test_count_distinct_active(mock_llm_client):
    """Test: 'Сколько разных видео получали новые просмотры 27 ноября 2025?'"""
    mock_llm_client.extract_params = AsyncMock(return_value={
        "intent": "count_distinct_active",
        "params": {
            "metric": "views",
            "date": "2025-11-27",
        },
        "confidence": 0.88,
    })

    text = "Сколько разных видео получали новые просмотры 27 ноября 2025?"
    result = await parse_query(text, mock_llm_client)

    assert result.intent == "count_distinct_active"
    assert result.metric == "views"
    assert result.date == date(2025, 11, 27)


@pytest.mark.asyncio
async def test_unknown_intent(mock_llm_client):
    """Test: Unknown query."""
    mock_llm_client.extract_params = AsyncMock(return_value={
        "intent": "unknown",
        "reason": "Не распознан интент",
        "confidence": 0.3,
    })

    text = "Какая погода на улице?"
    result = await parse_query(text, mock_llm_client)

    assert result.intent == "unknown"


@pytest.mark.asyncio
async def test_no_llm_client():
    """Test: Error when LLM client not provided."""
    text = "Сколько всего видео?"

    with pytest.raises(NLProcessingError) as exc_info:
        await parse_query(text, llm_client=None)

    assert exc_info.value.code == "LLM_NOT_AVAILABLE"


@pytest.mark.asyncio
async def test_llm_error(mock_llm_client):
    """Test: LLM parsing error."""
    mock_llm_client.extract_params = AsyncMock(side_effect=Exception("LLM error"))

    text = "Сколько всего видео?"

    with pytest.raises(NLProcessingError) as exc_info:
        await parse_query(text, mock_llm_client)

    assert exc_info.value.code == "NL_PARSE_FAILED"
