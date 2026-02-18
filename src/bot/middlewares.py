"""Bot middlewares for logging and rate limiting."""

from collections import defaultdict
from datetime import datetime, timedelta
from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware
from aiogram.types import Message, Update
import structlog

logger = structlog.get_logger()


class LoggingMiddleware(BaseMiddleware):
    """Middleware for logging incoming messages."""

    async def __call__(
        self,
        handler: Callable[[Message, Dict[str, Any]], Awaitable[Any]],
        event: Message,
        data: Dict[str, Any],
    ) -> Any:
        """Log incoming message and call handler."""
        log = logger.bind(
            user_id=event.from_user.id if event.from_user else None,
            chat_id=event.chat.id,
            message_id=event.message_id,
        )

        log.info("message_received", text=event.text)
        data["start_time"] = datetime.now()

        try:
            result = await handler(event, data)
            elapsed = (datetime.now() - data["start_time"]).total_seconds() * 1000
            log.info("message_processed", elapsed_ms=elapsed)
            return result
        except Exception as e:
            log.error("message_error", error=str(e))
            raise


class RateLimitMiddleware(BaseMiddleware):
    """
    Simple rate limiting middleware.

    Limits: 5 requests per minute per user, burst of 2
    """

    def __init__(self):
        """Initialize rate limiter."""
        # user_id -> list of request timestamps
        self.requests: Dict[int, list[datetime]] = defaultdict(list)
        self.rate_limit = 5  # requests per window
        self.window = timedelta(minutes=1)
        self.burst = 2  # max requests in 5 seconds

    async def __call__(
        self,
        handler: Callable[[Message, Dict[str, Any]], Awaitable[Any]],
        event: Message,
        data: Dict[str, Any],
    ) -> Any:
        """Check rate limit and call handler if allowed."""
        user_id = event.from_user.id if event.from_user else 0
        now = datetime.now()

        # Clean old requests
        self.requests[user_id] = [
            ts for ts in self.requests[user_id] if now - ts < self.window
        ]

        # Check burst limit (requests in last 5 seconds)
        recent = [ts for ts in self.requests[user_id] if now - ts < timedelta(seconds=5)]
        if len(recent) >= self.burst:
            logger.warning("rate_limit_burst", user_id=user_id)
            await event.answer("Слишком быстро! Подождите немного.")
            return None

        # Check rate limit
        if len(self.requests[user_id]) >= self.rate_limit:
            logger.warning("rate_limit_exceeded", user_id=user_id)
            await event.answer(
                "Слишком много запросов. Попробуйте через минуту.",
            )
            return None

        # Record request
        self.requests[user_id].append(now)

        return await handler(event, data)
