"""Database repository with typed methods for video analytics queries."""

from datetime import date
from typing import Optional

import asyncpg
import structlog

from src.core.security import get_metric_columns, sanitize_uuid, validate_metric

logger = structlog.get_logger()


class VideoRepository:
    """Repository for video analytics database operations."""

    def __init__(self, pool: asyncpg.Pool):
        """
        Initialize repository.

        Args:
            pool: asyncpg connection pool
        """
        self.pool = pool

    async def count_all_videos(self) -> int:
        """
        Count total number of videos in the system.

        Returns:
            Total video count
        """
        query = "SELECT COUNT(*) FROM videos"
        async with self.pool.acquire() as conn:
            result = await conn.fetchval(query)
            return int(result) if result else 0

    async def count_videos_by_creator_date(
        self,
        creator_id: str,
        date_from: date,
        date_to: date,
    ) -> int:
        """
        Count videos by creator within date range.

        Args:
            creator_id: Creator UUID
            date_from: Start date (inclusive)
            date_to: End date (inclusive)

        Returns:
            Video count for the creator in the date range
        """
        query = """
            SELECT COUNT(*) FROM videos
            WHERE creator_id = $1
            AND video_created_at >= $2
            AND video_created_at < $3 + INTERVAL '1 day'
        """
        sanitized_creator_id = sanitize_uuid(creator_id)
        async with self.pool.acquire() as conn:
            result = await conn.fetchval(query, sanitized_creator_id, date_from, date_to)
            return int(result) if result else 0

    async def count_videos_by_views_threshold(self, threshold: int) -> int:
        """
        Count videos with views greater than threshold.

        Args:
            threshold: Minimum views count

        Returns:
            Video count with views > threshold
        """
        query = "SELECT COUNT(*) FROM videos WHERE views_count > $1"
        async with self.pool.acquire() as conn:
            result = await conn.fetchval(query, threshold)
            return int(result) if result else 0

    async def sum_delta_by_date(self, target_date: date, metric: str = "views") -> int:
        """
        Sum delta values for all videos on a specific date.

        Args:
            target_date: Date to sum deltas for
            metric: Metric type (views, likes, comments, reports)

        Returns:
            Sum of delta values for the metric on the date
        """
        if not validate_metric(metric):
            logger.warning("invalid_metric", metric=metric)
            metric = "views"

        _, delta_column = get_metric_columns(metric)
        # Use date range instead of DATE() function for index compatibility
        query = f"""
            SELECT COALESCE(SUM({delta_column}), 0)
            FROM video_snapshots
            WHERE created_at >= $1::date
            AND created_at < ($1::date + INTERVAL '1 day')
        """
        async with self.pool.acquire() as conn:
            result = await conn.fetchval(query, target_date)
            return int(result) if result else 0

    async def count_distinct_active_videos(
        self,
        target_date: date,
        metric: str = "views",
    ) -> int:
        """
        Count distinct videos that had activity on a specific date.

        Args:
            target_date: Date to check activity for
            metric: Metric type (views, likes, comments, reports)

        Returns:
            Count of distinct videos with activity
        """
        if not validate_metric(metric):
            logger.warning("invalid_metric", metric=metric)
            metric = "views"

        _, delta_column = get_metric_columns(metric)
        # Use date range instead of DATE() function for index compatibility
        query = f"""
            SELECT COUNT(DISTINCT video_id)
            FROM video_snapshots
            WHERE created_at >= $1::date
            AND created_at < ($1::date + INTERVAL '1 day')
            AND {delta_column} > 0
        """
        async with self.pool.acquire() as conn:
            result = await conn.fetchval(query, target_date)
            return int(result) if result else 0

    async def execute_custom_query(
        self,
        query: str,
        *params,
    ) -> Optional[int]:
        """
        Execute a custom read-only query and return single integer result.

        Args:
            query: SQL query string
            *params: Query parameters

        Returns:
            Query result as integer or None
        """
        async with self.pool.acquire() as conn:
            result = await conn.fetchval(query, *params)
            return int(result) if result is not None else 0
