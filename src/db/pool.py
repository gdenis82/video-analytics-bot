"""Database connection pool management."""

import asyncpg
import structlog
from config.settings import Settings

logger = structlog.get_logger()


async def create_pool(settings: Settings) -> asyncpg.Pool:
    """
    Create asyncpg connection pool.

    Args:
        settings: Application settings

    Returns:
        asyncpg.Pool instance
    """
    logger.info(
        "creating_db_pool",
        url=settings.database_url.split("@")[-1],  # Hide credentials
        min_size=settings.db_pool_min_size,
        max_size=settings.db_pool_max_size,
    )

    pool = await asyncpg.create_pool(
        dsn=settings.database_url,
        min_size=settings.db_pool_min_size,
        max_size=settings.db_pool_max_size,
        command_timeout=settings.db_command_timeout,
        server_settings={
            "application_name": "video_analytics_bot",
            "timezone": "UTC",
        },
    )

    # Verify pool is working
    async with pool.acquire() as conn:
        result = await conn.fetchval("SELECT 1")
        if result != 1:
            raise RuntimeError("Database connection verification failed")

    logger.info("db_pool_created")
    return pool


async def close_pool(pool: asyncpg.Pool) -> None:
    """
    Close database connection pool.

    Args:
        pool: Pool to close
    """
    logger.info("closing_db_pool")
    await pool.close()
    logger.info("db_pool_closed")


async def check_health(pool: asyncpg.Pool) -> bool:
    """
    Check database connectivity.

    Args:
        pool: Database pool

    Returns:
        True if database is accessible
    """
    try:
        async with pool.acquire() as conn:
            await conn.fetchval("SELECT 1")
        return True
    except Exception as e:
        logger.error("health_check_failed", error=str(e))
        return False
