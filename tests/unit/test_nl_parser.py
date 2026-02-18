"""Tests for LLM-based SQL generation."""

import pytest
from datetime import date
from unittest.mock import AsyncMock

from src.nl_engine.llm_sql import generate_sql_query
from src.core.exceptions import NLProcessingError


@pytest.fixture
def mock_llm_client():
    """Create mock LLM client."""
    client = AsyncMock()
    return client


@pytest.mark.anyio
async def test_generate_count_all_videos(mock_llm_client):
    """Test: 'Сколько всего видео есть в системе?'"""
    mock_llm_client.extract_params = AsyncMock(return_value={
        "sql": "SELECT COUNT(*) FROM videos",
        "params": [],
        "explanation": "Total video count",
    })

    text = "Сколько всего видео есть в системе?"
    result = await generate_sql_query(text, mock_llm_client)

    assert "COUNT" in result.sql.upper()
    assert "videos" in result.sql.lower()
    assert result.params == []


@pytest.mark.anyio
async def test_generate_count_by_creator(mock_llm_client):
    """Test: 'Сколько видео у креатора с id ...?'"""
    mock_llm_client.extract_params = AsyncMock(return_value={
        "sql": "SELECT COUNT(*) FROM videos WHERE creator_id = $1",
        "params": ["aca1061a9d324ecf8c3fa2bb32d7be63"],
        "explanation": "Count videos by creator",
    })

    text = "Сколько видео у креатора с id aca1061a9d324ecf8c3fa2bb32d7be63?"
    result = await generate_sql_query(text, mock_llm_client)

    assert "creator_id" in result.sql
    assert len(result.params) == 1


@pytest.mark.anyio
async def test_generate_count_by_views(mock_llm_client):
    """Test: 'Сколько видео набрало больше 100 000 просмотров?'"""
    mock_llm_client.extract_params = AsyncMock(return_value={
        "sql": "SELECT COUNT(*) FROM videos WHERE views_count > $1",
        "params": [100000],
        "explanation": "Videos with views > 100000",
    })

    text = "Сколько видео набрало больше 100 000 просмотров за всё время?"
    result = await generate_sql_query(text, mock_llm_client)

    assert "views_count" in result.sql
    assert result.params == [100000]


@pytest.mark.anyio
async def test_generate_sum_delta_by_date(mock_llm_client):
    """Test: 'На сколько просмотров в сумме выросли все видео 28 ноября 2025?'"""
    mock_llm_client.extract_params = AsyncMock(return_value={
        "sql": "SELECT COALESCE(SUM(delta_views_count), 0) FROM video_snapshots WHERE CAST(created_at AS DATE) = $1",
        "params": ["2025-11-28"],
        "explanation": "Sum delta views for date",
    })

    text = "На сколько просмотров в сумме выросли все видео 28 ноября 2025?"
    result = await generate_sql_query(text, mock_llm_client)

    assert "SUM" in result.sql.upper()
    assert "delta_views_count" in result.sql


@pytest.mark.anyio
async def test_generate_count_distinct_active(mock_llm_client):
    """Test: 'Сколько разных видео получали новые просмотры 27 ноября 2025?'"""
    mock_llm_client.extract_params = AsyncMock(return_value={
        "sql": "SELECT COUNT(DISTINCT video_id) FROM video_snapshots WHERE CAST(created_at AS DATE) = $1 AND delta_views_count > 0",
        "params": ["2025-11-27"],
        "explanation": "Distinct active videos",
    })

    text = "Сколько разных видео получали новые просмотры 27 ноября 2025?"
    result = await generate_sql_query(text, mock_llm_client)

    assert "DISTINCT" in result.sql.upper()
    assert "video_id" in result.sql


@pytest.mark.anyio
async def test_no_llm_client():
    """Test: Error when LLM client not provided."""
    text = "Сколько всего видео?"

    with pytest.raises(NLProcessingError) as exc_info:
        await generate_sql_query(text, llm_client=None)

    assert exc_info.value.code == "LLM_NOT_AVAILABLE"


@pytest.mark.anyio
async def test_llm_error(mock_llm_client):
    """Test: LLM parsing error."""
    mock_llm_client.extract_params = AsyncMock(side_effect=Exception("LLM error"))

    text = "Сколько всего видео?"

    with pytest.raises(NLProcessingError) as exc_info:
        await generate_sql_query(text, mock_llm_client)

    assert exc_info.value.code == "LLM_SQL_GENERATION_FAILED"
