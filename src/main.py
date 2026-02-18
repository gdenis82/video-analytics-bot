"""Main entry point for the video analytics bot."""

import asyncio
import sys

import structlog
from config.settings import settings
from src.bot.factory import create_bot, dispose_bot
from src.bot.handlers import create_router
from src.bot.middlewares import LoggingMiddleware, RateLimitMiddleware
from src.db.pool import close_pool, create_pool
from src.db.repository import VideoRepository
from src.nl_engine.llm_client import LLMClient

# Configure structured logging
import logging

structlog.configure(
    processors=[
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.dict_tracebacks,
        structlog.processors.JSONRenderer(),
    ],
    wrapper_class=structlog.make_filtering_bound_logger(
        getattr(logging, settings.log_level.upper(), logging.INFO),
    ),
    context_class=dict,
    logger_factory=structlog.PrintLoggerFactory(file=sys.stdout),
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger()


async def main() -> None:
    """Main application entry point."""
    logger.info("starting_bot")

    # Initialize components
    bot, dp = create_bot(settings)

    # Create database pool
    pool = await create_pool(settings)
    repository = VideoRepository(pool)

    # Create LLM client if configured
    llm_client: LLMClient | None = None
    if settings.is_llm_configured:
        try:
            llm_client = LLMClient(settings)
            logger.info("llm_client_initialized")
        except Exception as e:
            logger.warning("llm_client_init_failed", error=str(e))

    # Create router and register handlers
    router = create_router()

    # Add middlewares
    router.message.middleware(LoggingMiddleware())
    router.message.middleware(RateLimitMiddleware())

    # Register router with dispatcher
    dp.include_router(router)

    # Start polling
    try:
        logger.info("starting_polling")
        await dp.start_polling(
            bot,
            settings=settings,
            repository=repository,
            llm_client=llm_client,
        )
    except KeyboardInterrupt:
        logger.info("keyboard_interrupt")
    finally:
        # Cleanup
        await close_pool(pool)
        await dispose_bot(bot, dp)
        logger.info("bot_stopped")


if __name__ == "__main__":
    asyncio.run(main())
