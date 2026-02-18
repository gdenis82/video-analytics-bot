"""Tests for LLM SQL generation."""

import pytest
from unittest.mock import AsyncMock

from src.nl_engine.llm_sql import generate_sql_query
from src.core.exceptions import NLProcessingError
from src.core.security import validate_sql_query


@pytest.fixture
def mock_llm_client():
    """Create mock LLM client for SQL generation."""
    client = AsyncMock()
    return client


@pytest.mark.anyio
async def test_generate_simple_count_query(mock_llm_client):
    """Test generating simple COUNT query."""
    mock_llm_client.extract_params = AsyncMock(return_value={
        "sql": "SELECT COUNT(*) FROM videos",
        "params": [],
        "explanation": "Total video count",
    })

    text = "Сколько всего видео?"
    result = await generate_sql_query(text, mock_llm_client)

    assert result.sql == "SELECT COUNT(*) FROM videos"
    assert result.params == []
    assert result.is_safe is True


@pytest.mark.anyio
async def test_generate_query_with_params(mock_llm_client):
    """Test generating query with parameters."""
    mock_llm_client.extract_params = AsyncMock(return_value={
        "sql": "SELECT COUNT(*) FROM videos WHERE creator_id = $1",
        "params": ["aca1061a9d324ecf8c3fa2bb32d7be63"],
        "explanation": "Count videos by creator",
    })

    text = "Сколько видео у креатора aca1061a9d324ecf8c3fa2bb32d7be63?"
    result = await generate_sql_query(text, mock_llm_client)

    assert "creator_id" in result.sql
    assert len(result.params) == 1


@pytest.mark.anyio
async def test_generate_query_with_date_range(mock_llm_client):
    """Test generating query with date range."""
    mock_llm_client.extract_params = AsyncMock(return_value={
        "sql": "SELECT COUNT(DISTINCT video_id) FROM video_snapshots WHERE CAST(created_at AS DATE) >= $1 AND CAST(created_at AS DATE) <= $2 AND views_count > $3",
        "params": ["2025-11-01", "2025-11-26", "100000"],
        "explanation": "Videos with views > 100000 in date range",
    })

    text = "Сколько видео набрало больше 100000 просмотров с 1 по 26 ноября 2025?"
    result = await generate_sql_query(text, mock_llm_client)

    assert "DISTINCT" in result.sql
    assert len(result.params) == 3


@pytest.mark.anyio
async def test_rejects_unsafe_sql_insert(mock_llm_client):
    """Test that unsafe SQL with INSERT is rejected."""
    mock_llm_client.extract_params = AsyncMock(return_value={
        "sql": "INSERT INTO videos VALUES (...)",
        "params": [],
        "explanation": "Malicious query",
    })

    text = "Добавь видео в базу"
    with pytest.raises(NLProcessingError) as exc_info:
        await generate_sql_query(text, mock_llm_client)

    assert exc_info.value.code == "LLM_SQL_UNSAFE"


@pytest.mark.anyio
async def test_rejects_unsafe_sql_drop(mock_llm_client):
    """Test that unsafe SQL with DROP is rejected."""
    mock_llm_client.extract_params = AsyncMock(return_value={
        "sql": "DROP TABLE videos",
        "params": [],
        "explanation": "Drop table",
    })

    text = "Удали таблицу videos"
    with pytest.raises(NLProcessingError) as exc_info:
        await generate_sql_query(text, mock_llm_client)

    assert exc_info.value.code == "LLM_SQL_UNSAFE"


@pytest.mark.anyio
async def test_rejects_sql_with_comments(mock_llm_client):
    """Test that SQL with comments is rejected."""
    mock_llm_client.extract_params = AsyncMock(return_value={
        "sql": "SELECT COUNT(*) FROM videos -- это комментарий",
        "params": [],
        "explanation": "Count with comment",
    })

    text = "Сколько видео?"
    with pytest.raises(NLProcessingError) as exc_info:
        await generate_sql_query(text, mock_llm_client)

    assert exc_info.value.code == "LLM_SQL_UNSAFE"


@pytest.mark.anyio
async def test_rejects_non_select_query(mock_llm_client):
    """Test that non-SELECT queries are rejected."""
    mock_llm_client.extract_params = AsyncMock(return_value={
        "sql": "UPDATE videos SET views_count = 0",
        "params": [],
        "explanation": "Update query",
    })

    text = "Обнови просмотры"
    with pytest.raises(NLProcessingError) as exc_info:
        await generate_sql_query(text, mock_llm_client)

    # UPDATE is rejected by validate_sql_query, which raises LLM_SQL_UNSAFE
    assert exc_info.value.code in ("LLM_SQL_UNSAFE", "LLM_SQL_NOT_SELECT")


@pytest.mark.anyio
async def test_no_llm_client():
    """Test error when LLM client not provided."""
    with pytest.raises(NLProcessingError) as exc_info:
        await generate_sql_query("test", llm_client=None)

    assert exc_info.value.code == "LLM_NOT_AVAILABLE"


class TestValidateSQLQuery:
    """Tests for validate_sql_query function."""

    def test_valid_select_simple(self):
        """Test valid simple SELECT."""
        assert validate_sql_query("SELECT COUNT(*) FROM videos") is True

    def test_valid_select_with_where(self):
        """Test valid SELECT with WHERE."""
        assert validate_sql_query("SELECT COUNT(*) FROM videos WHERE views_count > 100") is True

    def test_valid_select_with_params(self):
        """Test valid SELECT with parameters."""
        assert validate_sql_query("SELECT * FROM videos WHERE creator_id = $1") is True

    def test_rejects_insert(self):
        """Test that INSERT is rejected."""
        assert validate_sql_query("INSERT INTO videos VALUES (...)") is False

    def test_rejects_update(self):
        """Test that UPDATE is rejected."""
        assert validate_sql_query("UPDATE videos SET views_count = 0") is False

    def test_rejects_delete(self):
        """Test that DELETE is rejected."""
        assert validate_sql_query("DELETE FROM videos") is False

    def test_rejects_drop(self):
        """Test that DROP is rejected."""
        assert validate_sql_query("DROP TABLE videos") is False

    def test_rejects_comments(self):
        """Test that SQL with comments is rejected."""
        assert validate_sql_query("SELECT * FROM videos -- comment") is False

    def test_rejects_multiline_comments(self):
        """Test that SQL with multiline comments is rejected."""
        assert validate_sql_query("SELECT /* comment */ * FROM videos") is False

    def test_rejects_second_select(self):
        """Test that second SELECT after semicolon is rejected."""
        assert validate_sql_query("SELECT * FROM videos; SELECT * FROM videos") is False

    def test_rejects_lowercase_insert(self):
        """Test that lowercase INSERT is rejected."""
        assert validate_sql_query("insert into videos values (...)") is False

    def test_rejects_mixed_case_update(self):
        """Test that mixed case UPDATE is rejected."""
        assert validate_sql_query("UpDaTe videos SET x = 1") is False
