"""Pytest fixtures for tests."""

import asyncio
from typing import Any, AsyncGenerator, Generator
from unittest.mock import AsyncMock, MagicMock

import asyncpg
import pytest
from config.settings import Settings

from src.db.pool import create_pool
from src.db.repository import VideoRepository
from src.nl_engine.parser import QueryParams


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
    """Create mock LLM client."""
    client = AsyncMock()
    client.extract_params = AsyncMock(return_value={
        "intent": "count_videos_total",
        "params": {},
        "confidence": 1.0,
    })
    return client


@pytest.fixture
def sample_query_params() -> QueryParams:
    """Sample query parameters for testing."""
    return QueryParams(
        intent="count_videos_total",
        confidence=1.0,
    )


@pytest.fixture
def sample_creator_query() -> QueryParams:
    """Sample creator date range query."""
    from datetime import date
    return QueryParams(
        intent="count_videos_by_creator_date",
        creator_id="aca1061a9d324ecf8c3fa2bb32d7be63",
        date_from=date(2025, 11, 1),
        date_to=date(2025, 11, 5),
        confidence=0.9,
    )


@pytest.fixture
def sample_views_threshold_query() -> QueryParams:
    """Sample views threshold query."""
    return QueryParams(
        intent="count_videos_by_views",
        views_threshold=100000,
        confidence=0.92,
    )


@pytest.fixture
def sample_sum_delta_query() -> QueryParams:
    """Sample sum delta query."""
    from datetime import date
    return QueryParams(
        intent="sum_delta_by_date",
        date=date(2025, 11, 28),
        metric="views",
        confidence=0.88,
    )


@pytest.fixture
def sample_distinct_active_query() -> QueryParams:
    """Sample distinct active query."""
    from datetime import date
    return QueryParams(
        intent="count_distinct_active",
        date=date(2025, 11, 27),
        metric="views",
        confidence=0.88,
    )
