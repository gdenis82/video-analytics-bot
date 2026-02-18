"""Telegram bot message handlers."""

from aiogram import F, Router
from aiogram.types import Message
import structlog

from config.settings import Settings
from src.core.exceptions import BotError, NLProcessingError
from src.db.repository import VideoRepository
from src.nl_engine.llm_client import LLMClient
from src.nl_engine.parser import parse_query

logger = structlog.get_logger()


def create_router() -> Router:
    """Create and configure message router."""
    router = Router()
    router.message.register(handle_message, F.text)
    return router


async def handle_message(
    message: Message,
    settings: Settings,
    repository: VideoRepository,
    llm_client: LLMClient | None = None,
) -> None:
    """
    Handle incoming text message.

    Args:
        message: Telegram message
        settings: Application settings
        repository: Database repository
        llm_client: Optional LLM client for fallback
    """
    text = message.text or ""
    log = logger.bind(
        user_id=message.from_user.id if message.from_user else None,
        chat_id=message.chat.id,
    )

    try:
        # Parse natural language query
        params = await parse_query(text, llm_client)
        log.info("query_parsed", intent=params.intent, confidence=params.confidence)

        # Execute query based on intent
        result = await execute_intent(params, repository)

        # Send response (single number)
        response = str(result)
        await message.answer(response)
        log.info("response_sent", result=result)

    except NLProcessingError as e:
        log.warning("nl_processing_error", code=e.code, message=e.message)
        await message.answer("Не понял вопрос. Попробуйте перефразировать.")

    except BotError as e:
        log.error("bot_error", code=e.code, message=e.message)
        await message.answer("Произошла ошибка. Попробуйте позже.")

    except Exception as e:
        log.exception("unexpected_error", error=str(e))
        await message.answer("Произошла ошибка. Мы уже работаем над этим.")


async def execute_intent(params, repository: VideoRepository) -> int:
    """
    Execute database query based on parsed intent.

    Args:
        params: Parsed query parameters
        repository: Database repository

    Returns:
        Query result as integer

    Raises:
        NLProcessingError: If required parameters are missing
    """
    intent = params.intent

    if intent == "count_videos_total":
        return await repository.count_all_videos()

    elif intent == "count_videos_by_creator_date":
        if not params.creator_id or not params.date_from or not params.date_to:
            raise NLProcessingError(
                "Missing required parameters for count_videos_by_creator_date",
                code="NL_MISSING_PARAMS",
            )
        return await repository.count_videos_by_creator_date(
            params.creator_id,
            params.date_from,
            params.date_to,
        )

    elif intent == "count_videos_by_views":
        if params.views_threshold is None:
            raise NLProcessingError(
                "Missing views_threshold for count_videos_by_views",
                code="NL_MISSING_PARAMS",
            )
        return await repository.count_videos_by_views_threshold(params.views_threshold)

    elif intent == "sum_delta_by_date":
        if not params.date:
            raise NLProcessingError(
                "Missing date for sum_delta_by_date",
                code="NL_MISSING_PARAMS",
            )
        return await repository.sum_delta_by_date(params.date, params.metric)

    elif intent == "count_distinct_active":
        if not params.date:
            raise NLProcessingError(
                "Missing date for count_distinct_active",
                code="NL_MISSING_PARAMS",
            )
        return await repository.count_distinct_active_videos(params.date, params.metric)

    else:
        raise NLProcessingError(
            f"Unknown intent: {intent}",
            code="NL_UNKNOWN_INTENT",
        )
