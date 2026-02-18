"""Telegram bot message handlers."""

from aiogram import F, Router
from aiogram.types import Message
import structlog

from config.settings import Settings
from src.core.exceptions import BotError, NLProcessingError
from src.db.repository import VideoRepository
from src.nl_engine.llm_client import LLMClient
from src.nl_engine.llm_sql import generate_sql_query
from src.nl_engine.parser import parse_query

logger = structlog.get_logger()

# Префикс для активации LLM SQL режима
LLM_SQL_PREFIX = "--llm-sql"


def create_router() -> Router:
    """Create and configure message router."""
    router = Router()
    router.message.register(handle_message, F.text)
    return router


async def handle_message(
    message: Message,
    settings: Settings,
    repository: VideoRepository,
    llm_client: LLMClient,
) -> None:
    """
    Handle incoming text message.

    Args:
        message: Telegram message
        settings: Application settings
        repository: Database repository
        llm_client: LLM client for parsing
    """
    text = message.text or ""
    log = logger.bind(
        user_id=message.from_user.id if message.from_user else None,
        chat_id=message.chat.id,
    )

    try:
        # Check if LLM SQL mode is requested
        if text.strip().startswith(LLM_SQL_PREFIX):
            # LLM SQL mode - generate and execute SQL
            query_text = text[len(LLM_SQL_PREFIX):].strip()
            result = await handle_llm_sql_mode(query_text, llm_client, repository)
        else:
            # Standard mode - parse intent and execute
            result = await handle_standard_mode(text, llm_client, repository)

        # Send response (single number)
        response = str(result)
        await message.answer(response)
        log.info("response_sent", result=result)

    except NLProcessingError as e:
        log.warning("nl_processing_error", code=e.code, message=e.message)
        await message.answer(f"Ошибка: {e.message}")

    except BotError as e:
        log.error("bot_error", code=e.code, message=e.message)
        await message.answer("Произошла ошибка. Попробуйте позже.")

    except Exception as e:
        log.exception("unexpected_error", error=str(e))
        await message.answer("Произошла ошибка. Мы уже работаем над этим.")


async def handle_standard_mode(
    text: str,
    llm_client: LLMClient,
    repository: VideoRepository,
) -> int:
    """
    Handle standard mode (intent-based parsing).

    Args:
        text: User's question
        llm_client: LLM client
        repository: Database repository

    Returns:
        Query result as integer
    """
    params = await parse_query(text, llm_client)
    logger.info("query_parsed", intent=params.intent, confidence=params.confidence)
    return await execute_intent(params, repository)


async def handle_llm_sql_mode(
    query_text: str,
    llm_client: LLMClient,
    repository: VideoRepository,
) -> int:
    """
    Handle LLM SQL mode (direct SQL generation).

    Args:
        query_text: User's question (without prefix)
        llm_client: LLM client
        repository: Database repository

    Returns:
        Query result as integer

    Raises:
        NLProcessingError: If SQL generation or execution fails
    """
    from datetime import date

    # Generate SQL query using LLM
    sql_query = await generate_sql_query(query_text, llm_client)

    logger.info(
        "llm_sql_mode_executing",
        sql=sql_query.sql[:200],
        params=sql_query.params,
        explanation=sql_query.explanation[:100],
    )

    # Convert string dates to date objects for asyncpg
    converted_params = []
    for param in sql_query.params:
        if isinstance(param, str):
            # Try to parse as date (YYYY-MM-DD format)
            try:
                if len(param) == 10 and param[4] == '-' and param[7] == '-':
                    # Looks like a date string
                    converted_params.append(date.fromisoformat(param))
                else:
                    converted_params.append(param)
            except ValueError:
                # Not a valid date, keep as string
                converted_params.append(param)
        else:
            converted_params.append(param)

    # Execute generated SQL
    async with repository.pool.acquire() as conn:
        try:
            # Try to fetch single value first (for COUNT, SUM, AVG etc.)
            result = await conn.fetchval(sql_query.sql, *converted_params)
        except Exception as e:
            logger.warning("fetchval_failed", error=str(e))
            # If fetchval fails, try fetchrow (multiple columns)
            try:
                row = await conn.fetchrow(sql_query.sql, *converted_params)
                if row:
                    # Return first numeric value found
                    for value in row.values():
                        if isinstance(value, (int, float)) and not isinstance(value, bool):
                            result = int(value) if isinstance(value, float) else value
                            break
                    else:
                        result = 0
                else:
                    result = 0
            except Exception as e2:
                logger.error("sql_execution_error", error=str(e2))
                raise NLProcessingError(
                    f"Ошибка выполнения запроса: {str(e2)[:100]}",
                    code="SQL_EXECUTION_ERROR",
                )

    if result is None:
        result = 0

    return int(result)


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
        if not params.creator_id:
            raise NLProcessingError(
                "Missing required creator_id for count_videos_by_creator_date",
                code="NL_MISSING_PARAMS",
            )
        # date_from и date_to опциональны — если не указаны, считаем без фильтра по дате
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
        # date опционален, может быть запрошен период через date_from/date_to
        return await repository.count_videos_by_views_threshold(
            params.views_threshold,
            params.date,
            params.date_from,
            params.date_to,
        )

    elif intent == "sum_delta_by_date":
        # date опционален, может быть запрошен период через date_from/date_to
        return await repository.sum_delta_by_date(
            params.date,
            params.metric,
            params.date_from,
            params.date_to,
        )

    elif intent == "count_distinct_active":
        # date опционален, может быть запрошен период через date_from/date_to
        return await repository.count_distinct_active_videos(
            params.date,
            params.metric,
            params.date_from,
            params.date_to,
        )

    else:
        raise NLProcessingError(
            f"Unknown intent: {intent}",
            code="NL_UNKNOWN_INTENT",
        )
