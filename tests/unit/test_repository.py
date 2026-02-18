"""Tests for database repository."""

import pytest
from unittest.mock import AsyncMock, MagicMock
from datetime import date

from src.db.repository import VideoRepository


@pytest.fixture
def mock_pool() -> MagicMock:
    """Create mock asyncpg pool."""
    pool = MagicMock()
    pool.acquire = MagicMock()
    return pool


@pytest.fixture
def mock_connection() -> AsyncMock:
    """Create mock asyncpg connection."""
    conn = AsyncMock()
    conn.fetchval = AsyncMock(return_value=42)
    return conn


@pytest.mark.anyio
async def test_count_all_videos(mock_pool, mock_connection):
    """Test count_all_videos method."""
    mock_pool.acquire.return_value.__aenter__.return_value = mock_connection

    repo = VideoRepository(mock_pool)
    result = await repo.count_all_videos()

    assert result == 42
    mock_connection.fetchval.assert_called_once_with("SELECT COUNT(*) FROM videos")


@pytest.mark.anyio
async def test_count_videos_by_creator_date(mock_pool, mock_connection):
    """Test count_videos_by_creator_date method."""
    mock_pool.acquire.return_value.__aenter__.return_value = mock_connection

    repo = VideoRepository(mock_pool)
    result = await repo.count_videos_by_creator_date(
        creator_id="aca1061a9d324ecf8c3fa2bb32d7be63",
        date_from=date(2025, 11, 1),
        date_to=date(2025, 11, 5),
    )

    assert result == 42
    assert mock_connection.fetchval.called


@pytest.mark.anyio
async def test_count_videos_by_views_threshold(mock_pool, mock_connection):
    """Test count_videos_by_views_threshold method without date."""
    mock_pool.acquire.return_value.__aenter__.return_value = mock_connection

    repo = VideoRepository(mock_pool)
    result = await repo.count_videos_by_views_threshold(threshold=100000)

    assert result == 42
    mock_connection.fetchval.assert_called_once_with(
        "SELECT COUNT(*) FROM videos WHERE views_count > $1",
        100000,
    )


@pytest.mark.anyio
async def test_count_videos_by_views_threshold_with_date(mock_pool, mock_connection):
    """Test count_videos_by_views_threshold method with single date."""
    mock_pool.acquire.return_value.__aenter__.return_value = mock_connection

    repo = VideoRepository(mock_pool)
    result = await repo.count_videos_by_views_threshold(
        threshold=100000,
        target_date=date(2025, 11, 26),
    )

    assert result == 42
    assert mock_connection.fetchval.called


@pytest.mark.anyio
async def test_count_videos_by_views_threshold_with_date_range(mock_pool, mock_connection):
    """Test count_videos_by_views_threshold method with date range."""
    mock_pool.acquire.return_value.__aenter__.return_value = mock_connection

    repo = VideoRepository(mock_pool)
    result = await repo.count_videos_by_views_threshold(
        threshold=100000,
        date_from=date(2025, 11, 1),
        date_to=date(2025, 11, 26),
    )

    assert result == 42
    assert mock_connection.fetchval.called


@pytest.mark.anyio
async def test_sum_delta_by_date(mock_pool, mock_connection):
    """Test sum_delta_by_date method."""
    mock_pool.acquire.return_value.__aenter__.return_value = mock_connection

    repo = VideoRepository(mock_pool)
    result = await repo.sum_delta_by_date(target_date=date(2025, 11, 28), metric="views")

    assert result == 42
    assert mock_connection.fetchval.called


@pytest.mark.anyio
async def test_count_distinct_active_videos(mock_pool, mock_connection):
    """Test count_distinct_active_videos method."""
    mock_pool.acquire.return_value.__aenter__.return_value = mock_connection

    repo = VideoRepository(mock_pool)
    result = await repo.count_distinct_active_videos(
        target_date=date(2025, 11, 27),
        metric="views",
    )

    assert result == 42
    assert mock_connection.fetchval.called


@pytest.mark.anyio
async def test_repository_returns_zero_on_none(mock_pool, mock_connection):
    """Test that repository returns 0 when DB returns None."""
    mock_connection.fetchval = AsyncMock(return_value=None)
    mock_pool.acquire.return_value.__aenter__.return_value = mock_connection

    repo = VideoRepository(mock_pool)
    result = await repo.count_all_videos()

    assert result == 0
