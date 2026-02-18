"""Telegram bot factory and configuration."""

import structlog
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from config.settings import Settings

logger = structlog.get_logger()


def create_bot(settings: Settings) -> tuple[Bot, Dispatcher]:
    """
    Create and configure Telegram bot.

    Args:
        settings: Application settings

    Returns:
        Tuple of (Bot, Dispatcher)
    """
    logger.info("creating_bot")

    bot = Bot(
        token=settings.telegram_bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )

    dp = Dispatcher()

    logger.info("bot_created", bot_username=bot.username)

    return bot, dp


async def dispose_bot(bot: Bot, dp: Dispatcher) -> None:
    """
    Properly close bot and dispatcher.

    Args:
        bot: Bot instance
        dp: Dispatcher instance
    """
    logger.info("disposing_bot")
    await dp.storage.close()
    await bot.session.close()
    logger.info("bot_disposed")
