"""Pytest fixtures for tests."""

import asyncio
from typing import Any, AsyncGenerator, Generator
from unittest.mock import AsyncMock, MagicMock

import asyncpg
import pytest
from config.settings import Settings

from src.db.pool import create_pool
from src.db.repository import VideoRepository


@pytest.fixture
def mock_settings() -> Settings:
    """Create mock settings for tests."""
    settings = MagicMock(spec=Settings)
    settings.database_url = "postgresql://test:test@localhost:5432/test_db"
    settings.db_pool_min_size = 1
    settings.db_pool_max_size = 2
    settings.db_command_timeout = 5.0
    settings.openai_api_key = None
    settings.is_llm_configured = False
    return settings


@pytest.fixture
def mock_llm_client() -> AsyncMock:
    """Create mock LLM client for SQL generation."""
    client = AsyncMock()
    client.extract_params = AsyncMock(return_value={
        "sql": "SELECT COUNT(*) FROM videos",
        "params": [],
        "explanation": "Total video count",
    })
    return client


@pytest.fixture
def mock_llm_client_with_params() -> AsyncMock:
    """Create mock LLM client with parameterized SQL."""
    client = AsyncMock()
    client.extract_params = AsyncMock(return_value={
        "sql": "SELECT COUNT(*) FROM videos WHERE creator_id = $1",
        "params": ["aca1061a9d324ecf8c3fa2bb32d7be63"],
        "explanation": "Count videos by creator",
    })
    return client


@pytest.fixture
def mock_llm_client_date_range() -> AsyncMock:
    """Create mock LLM client with date range SQL."""
    client = AsyncMock()
    client.extract_params = AsyncMock(return_value={
        "sql": "SELECT COUNT(DISTINCT video_id) FROM video_snapshots WHERE CAST(created_at AS DATE) >= $1 AND CAST(created_at AS DATE) <= $2 AND views_count > $3",
        "params": ["2025-11-01", "2025-11-26", "100000"],
        "explanation": "Videos with views > 100000 in date range",
    })
    return client
