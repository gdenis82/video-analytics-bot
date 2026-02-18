"""Run database migrations using Alembic."""

import asyncio
import os
import sys

import alembic.config
import structlog

logger = structlog.get_logger()


def main() -> int:
    """Run Alembic migrations."""
    logger.info("running_migrations")

    # Get DATABASE_URL from environment
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        logger.error("DATABASE_URL not set in environment")
        return 1

    # Run alembic upgrade head with explicit URL
    alembic_args = [
        "--raiseerr",
        "-x", f"url={database_url}",
        "upgrade", "head",
    ]

    try:
        alembic.config.main(argv=alembic_args)
        logger.info("migrations_completed")
        return 0
    except Exception as e:
        logger.error("migration_failed", error=str(e))
        return 1


if __name__ == "__main__":
    sys.exit(main())
