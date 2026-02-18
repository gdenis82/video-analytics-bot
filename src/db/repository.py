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
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
    ) -> int:
        """
        Count videos by creator within optional date range.

        Args:
            creator_id: Creator UUID
            date_from: Start date (inclusive, optional)
            date_to: End date (inclusive, optional)

        Returns:
            Video count for the creator (optionally filtered by date range)
        """
        # Build query dynamically based on provided parameters
        query_parts = ["SELECT COUNT(*) FROM videos WHERE creator_id = $1"]
        params: list[Any] = [sanitize_uuid(creator_id)]
        param_index = 2

        if date_from:
            query_parts.append(f"AND CAST(video_created_at AS DATE) >= ${param_index}")
            params.append(date_from)
            param_index += 1

        if date_to:
            query_parts.append(f"AND CAST(video_created_at AS DATE) <= ${param_index}")
            params.append(date_to)
            param_index += 1

        query = " ".join(query_parts)
        async with self.pool.acquire() as conn:
            result = await conn.fetchval(query, *params)
            return int(result) if result else 0

    async def count_videos_by_views_threshold(
        self,
        threshold: int,
        target_date: Optional[date] = None,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
    ) -> int:
        """
        Count videos with views greater than threshold.

        Args:
            threshold: Minimum views count
            target_date: Single date to check views on (optional)
            date_from: Start of date range (optional)
            date_to: End of date range (optional)

        Returns:
            Video count with views > threshold:
            - On specific date: from video_snapshots on that date
            - On date range: from video_snapshots (videos that exceeded threshold at least one day)
            - No date: from videos table (final stats)
        """
        if target_date:
            # Query snapshots for specific date
            query = """
                SELECT COUNT(*) FROM video_snapshots
                WHERE CAST(created_at AS DATE) = $1
                AND views_count > $2
            """
            params = [target_date, threshold]
        elif date_from and date_to:
            # Query snapshots for date range - count distinct videos that exceeded threshold
            # at least one day in the period
            query = """
                SELECT COUNT(DISTINCT video_id) FROM video_snapshots
                WHERE CAST(created_at AS DATE) >= $1
                AND CAST(created_at AS DATE) <= $2
                AND views_count > $3
            """
            params = [date_from, date_to, threshold]
        else:
            # Query final stats from videos table
            query = "SELECT COUNT(*) FROM videos WHERE views_count > $1"
            params = [threshold]
        
        async with self.pool.acquire() as conn:
            result = await conn.fetchval(query, *params)
            return int(result) if result else 0

    async def sum_delta_by_date(
        self,
        target_date: Optional[date] = None,
        metric: str = "views",
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
    ) -> int:
        """
        Sum delta values for all videos on a specific date or date range.

        Args:
            target_date: Single date to sum deltas for (optional)
            metric: Metric type (views, likes, comments, reports)
            date_from: Start of date range (optional, used if target_date is None)
            date_to: End of date range (optional, used if target_date is None)

        Returns:
            Sum of delta values for the metric on the date(s)
        """
        if not validate_metric(metric):
            logger.warning("invalid_metric", metric=metric)
            metric = "views"

        _, delta_column = get_metric_columns(metric)
        
        # Build query dynamically based on whether date or date range is provided
        if target_date:
            # Single date query
            query = f"""
                SELECT COALESCE(SUM({delta_column}), 0)
                FROM video_snapshots
                WHERE CAST(created_at AS DATE) = $1
            """
            params = [target_date]
        elif date_from and date_to:
            # Date range query
            query = f"""
                SELECT COALESCE(SUM({delta_column}), 0)
                FROM video_snapshots
                WHERE CAST(created_at AS DATE) >= $1
                AND CAST(created_at AS DATE) <= $2
            """
            params = [date_from, date_to]
        else:
            # No date filter - sum all time
            query = f"""
                SELECT COALESCE(SUM({delta_column}), 0)
                FROM video_snapshots
            """
            params = []
        
        async with self.pool.acquire() as conn:
            result = await conn.fetchval(query, *params)
            return int(result) if result else 0

    async def count_distinct_active_videos(
        self,
        target_date: Optional[date] = None,
        metric: str = "views",
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
    ) -> int:
        """
        Count distinct videos that had activity on a specific date or date range.

        Args:
            target_date: Single date to check activity for (optional)
            metric: Metric type (views, likes, comments, reports)
            date_from: Start of date range (optional, used if target_date is None)
            date_to: End of date range (optional, used if target_date is None)

        Returns:
            Count of distinct videos with activity (optionally filtered by date)
        """
        if not validate_metric(metric):
            logger.warning("invalid_metric", metric=metric)
            metric = "views"

        _, delta_column = get_metric_columns(metric)
        
        # Build query dynamically based on whether date or date range is provided
        if target_date:
            # Single date query
            query = f"""
                SELECT COUNT(DISTINCT video_id)
                FROM video_snapshots
                WHERE CAST(created_at AS DATE) = $1
                AND {delta_column} > 0
            """
            params = [target_date]
        elif date_from and date_to:
            # Date range query
            query = f"""
                SELECT COUNT(DISTINCT video_id)
                FROM video_snapshots
                WHERE CAST(created_at AS DATE) >= $1
                AND CAST(created_at AS DATE) <= $2
                AND {delta_column} > 0
            """
            params = [date_from, date_to]
        else:
            # No date filter - count all distinct videos with any activity
            query = f"""
                SELECT COUNT(DISTINCT video_id)
                FROM video_snapshots
                WHERE {delta_column} > 0
            """
            params = []
        
        async with self.pool.acquire() as conn:
            result = await conn.fetchval(query, *params)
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
