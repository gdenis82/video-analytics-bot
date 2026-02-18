"""Run database migrations using Alembic."""

import asyncio
import sys

import alembic.config
import structlog

logger = structlog.get_logger()


def main() -> int:
    """Run Alembic migrations."""
    logger.info("running_migrations")

    # Run alembic upgrade head
    alembic_args = ["--raiseerr", "upgrade", "head"]

    try:
        alembic.config.main(argv=alembic_args)
        logger.info("migrations_completed")
        return 0
    except Exception as e:
        logger.error("migration_failed", error=str(e))
        return 1


if __name__ == "__main__":
    sys.exit(main())
