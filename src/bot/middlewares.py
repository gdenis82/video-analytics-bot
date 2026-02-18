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

    Rate limit: 0 = disabled (no limits)
    """

    def __init__(self, rate_limit: int = 0, window: timedelta = timedelta(minutes=1), burst: int = 0):
        """Initialize rate limiter.

        Args:
            rate_limit: Max requests per window (0 = disabled)
            window: Time window for rate limiting
            burst: Max requests in 5 seconds (0 = disabled)
        """
        self.requests: Dict[int, list[datetime]] = defaultdict(list)
        self.rate_limit = rate_limit
        self.window = window
        self.burst = burst

    async def __call__(
        self,
        handler: Callable[[Message, Dict[str, Any]], Awaitable[Any]],
        event: Message,
        data: Dict[str, Any],
    ) -> Any:
        """Check rate limit and call handler if allowed."""
        # Rate limiting disabled
        if self.rate_limit == 0 and self.burst == 0:
            return await handler(event, data)

        user_id = event.from_user.id if event.from_user else 0
        now = datetime.now()

        # Clean old requests
        self.requests[user_id] = [
            ts for ts in self.requests[user_id] if now - ts < self.window
        ]

        # Check burst limit (requests in last 5 seconds)
        if self.burst > 0:
            recent = [ts for ts in self.requests[user_id] if now - ts < timedelta(seconds=5)]
            if len(recent) >= self.burst:
                logger.warning("rate_limit_burst", user_id=user_id)
                await event.answer("Слишком быстро! Подождите немного.")
                return None

        # Check rate limit
        if self.rate_limit > 0 and len(self.requests[user_id]) >= self.rate_limit:
            logger.warning("rate_limit_exceeded", user_id=user_id)
            await event.answer(
                "Слишком много запросов. Попробуйте через минуту.",
            )
            return None

        # Record request
        self.requests[user_id].append(now)

        return await handler(event, data)
