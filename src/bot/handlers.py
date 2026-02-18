"""Telegram bot message handlers."""

from datetime import date, datetime

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message
import structlog

from config.settings import Settings
from src.core.exceptions import BotError, NLProcessingError
from src.db.repository import VideoRepository
from src.nl_engine.llm_client import LLMClient
from src.nl_engine.llm_sql import generate_sql_query

logger = structlog.get_logger()

# Системные команды Telegram, которые нужно игнорировать
SYSTEM_COMMANDS = {
    "/start",
    "/help",
    "/settings",
    "/privacy",
    "/mybots",
    "/botfather",
    "/newbot",
    "/token",
    "/revoke",
    "/setname",
    "/setdescription",
    "/setabouttext",
    "/setuserpic",
    "/deletebot",
    "/inline",
    "/setinline",
    "/setinlinegeo",
    "/setjoingroups",
    "/setcommands",
    "/deletecommands",
}


def create_router() -> Router:
    """Create and configure message router."""
    router = Router()
    
    # Обработчики системных команд (отвечаем приветствием)
    router.message.register(handle_start, CommandStart())
    router.message.register(handle_help, Command("help"))
    
    # Обработчик текстовых сообщений (игнорирует команды)
    router.message.register(
        handle_message,
        F.text,
        ~F.text.startswith("/"),  # Игнорируем все команды
    )
    
    return router


async def handle_start(message: Message) -> None:
    """Handle /start command."""
    await message.answer(
        "👋 Привет! Я Video Analytics Bot.\n\n"
        "Задавайте мне вопросы о статистике видео, например:\n"
        "• Сколько всего видео есть в системе?\n"
        "• Сколько видео набрало больше 100000 просмотров?\n"
        "• На сколько просмотров выросли видео 28 ноября 2025?\n"
        "• Сколько видео у креатора с id ... вышло с 1 по 5 ноября?\n\n"
        "Я отвечу одним числом."
    )


async def handle_help(message: Message) -> None:
    """Handle /help command."""
    await message.answer(
        "🤖 Video Analytics Bot — аналитика видео по запросам на естественном языке.\n\n"
        "Примеры запросов:\n"
        "• Сколько всего видео?\n"
        "• Сколько видео набрало > 100000 просмотров?\n"
        "• На сколько просмотров выросли видео 28 ноября?\n"
        "• Сколько видео у креатора ... за период?\n\n"
        "Все запросы обрабатываются через AI — задавайте вопросы своими словами!"
    )


async def handle_message(
    message: Message,
    settings: Settings,
    repository: VideoRepository,
    llm_client: LLMClient,
) -> None:
    """
    Handle incoming text message.

    All queries are processed via LLM SQL generation.

    Args:
        message: Telegram message
        settings: Application settings
        repository: Database repository
        llm_client: LLM client for SQL generation
    """
    text = message.text or ""
    log = logger.bind(
        user_id=message.from_user.id if message.from_user else None,
        chat_id=message.chat.id,
    )

    try:
        # Generate and execute SQL query via LLM
        result = await handle_llm_sql_mode(text, llm_client, repository)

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


async def handle_llm_sql_mode(
    query_text: str,
    llm_client: LLMClient,
    repository: VideoRepository,
) -> int:
    """
    Handle LLM SQL mode (direct SQL generation).

    Args:
        query_text: User's question
        llm_client: LLM client
        repository: Database repository

    Returns:
        Query result as integer

    Raises:
        NLProcessingError: If SQL generation or execution fails
    """
    # Generate SQL query using LLM
    sql_query = await generate_sql_query(query_text, llm_client)

    logger.info(
        "llm_sql_mode_executing",
        sql=sql_query.sql,
        params=sql_query.params,
        explanation=sql_query.explanation[:100],
    )

    # Convert string dates to date/datetime objects for asyncpg
    converted_params = []
    for param in sql_query.params:
        if isinstance(param, str):
            # Try to parse as datetime (YYYY-MM-DD HH:MM:SS format)
            try:
                if len(param) == 19 and param[4] == '-' and param[7] == '-' and param[10] == ' ' and param[13] == ':':
                    # Looks like a datetime string - use naive datetime (no timezone)
                    # This allows PostgreSQL to interpret it in the session's timezone
                    dt = datetime.fromisoformat(param.replace('T', ' '))
                    # Don't set timezone - let PostgreSQL handle it
                    converted_params.append(dt)
                elif len(param) == 10 and param[4] == '-' and param[7] == '-':
                    # Looks like a date string
                    converted_params.append(date.fromisoformat(param))
                else:
                    # Try to parse as number (LLM may return numbers as strings)
                    try:
                        if '.' in param:
                            converted_params.append(float(param))
                        else:
                            converted_params.append(int(param))
                    except ValueError:
                        # Keep as string (e.g., UUID)
                        converted_params.append(param)
            except ValueError:
                # Not a valid date/datetime, keep as string
                converted_params.append(param)
        elif isinstance(param, float):
            # LLM sometimes returns floats for integers
            converted_params.append(int(param) if param.is_integer() else param)
        else:
            converted_params.append(param)

    # Execute generated SQL
    async with repository.pool.acquire() as conn:
        # Log final SQL with parameters
        final_sql = sql_query.sql
        for i, param in enumerate(converted_params, start=1):
            placeholder = f"${i}"
            if isinstance(param, datetime):
                # Format datetime for PostgreSQL TIMESTAMP (without timezone)
                # Use ::timestamp to avoid timezone conversion
                if f"${i}::timestamptz" in final_sql:
                    final_sql = final_sql.replace(f"${i}::timestamptz", f"'{param.strftime('%Y-%m-%d %H:%M:%S')}'::timestamp")
                else:
                    final_sql = final_sql.replace(placeholder, f"'{param.strftime('%Y-%m-%d %H:%M:%S')}'::timestamp")
            elif isinstance(param, date):
                final_sql = final_sql.replace(placeholder, f"'{param.isoformat()}'")
            elif isinstance(param, str):
                # UUID or other string
                final_sql = final_sql.replace(placeholder, f"'{param}'")
            elif isinstance(param, (int, float)):
                final_sql = final_sql.replace(placeholder, str(param))
            else:
                final_sql = final_sql.replace(placeholder, f"'{param}'")
        
        logger.info("sql_executing", final_sql=final_sql)
        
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
