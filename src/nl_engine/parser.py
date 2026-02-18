"""Natural language parser with regex-first approach and LLM fallback."""

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Literal, Optional

import structlog

from src.core.date_utils import parse_date_range, parse_russian_date
from src.core.exceptions import NLProcessingError
from src.core.security import sanitize_uuid

logger = structlog.get_logger()

IntentType = Literal[
    "count_videos_total",
    "count_videos_by_creator_date",
    "count_videos_by_views",
    "sum_delta_by_date",
    "count_distinct_active",
    "unknown",
]


@dataclass
class QueryParams:
    """Parsed query parameters."""

    intent: IntentType
    creator_id: Optional[str] = None
    date_from: Optional[date] = None
    date_to: Optional[date] = None
    date: Optional[date] = None
    views_threshold: Optional[int] = None
    metric: str = "views"
    confidence: float = 1.0


# Regex patterns for deterministic intent classification
INTENT_PATTERNS = [
    # 1. "Сколько всего видео есть в системе?"
    (
        "count_videos_total",
        re.compile(
            r"сколько\s+(всего\s+)?видео?\s*(есть\s+)?(в\s+системе)?\s*[\?\.]?",
            re.IGNORECASE,
        ),
    ),
    # 2. "Сколько видео у креатора с id ... вышло с X по Y?"
    (
        "count_videos_by_creator_date",
        re.compile(
            r"сколько\s+видео\s+"
            r"(?:у\s+креатора\s+(?:с\s+)?id\s+)?(?P<creator_id>[a-f0-9]{32})\s*"
            r"(?:вышло\s+)?(?P<date_range>с\s+.+?\s+по\s+.+?(?:\s+включительно)?|за\s+.+?)",
            re.IGNORECASE,
        ),
    ),
    # 3. "Сколько видео набрало больше N просмотров?"
    (
        "count_videos_by_views",
        re.compile(
            r"сколько\s+видео\s+"
            r"(?:набрало|получило)\s+"
            r"(?:больше|более|свыше)\s+"
            r"(?P<threshold>\d{1,3}(?:[\s,]?\d{3})*)\s+"
            r"просмотров?",
            re.IGNORECASE,
        ),
    ),
    # 4. "На сколько просмотров в сумме выросли все видео DATE?"
    (
        "sum_delta_by_date",
        re.compile(
            r"на\s+сколько\s+"
            r"(?P<metric>просмотров?|лайков?|комментариев?|жалоб?)\s+"
            r"(?:в\s+сумме|суммарно)\s+"
            r"(?:выросли|увеличились|изменились)\s+"
            r"(?:все\s+видео\s+)?(?P<date>.+?)(?:\s*[\?\.])?",
            re.IGNORECASE,
        ),
    ),
    # 5. "Сколько разных видео получали новые просмотры DATE?"
    (
        "count_distinct_active",
        re.compile(
            r"сколько\s+(?:разных|уникальных)\s+видео\s+"
            r"(?:получали|получило|имело)\s+"
            r"(?:новые\s+)?(?P<metric>просмотры?|лайки?|комментарии?|жалобы?)\s+"
            r"(?P<date>.+?)(?:\s*[\?\.])?",
            re.IGNORECASE,
        ),
    ),
]

# Metric mapping from Russian to English
METRIC_MAP = {
    "просмотров": "views",
    "просмотр": "views",
    "просмотры": "views",
    "лайков": "likes",
    "лайк": "likes",
    "лайки": "likes",
    "комментариев": "comments",
    "комментарий": "comments",
    "комментарии": "comments",
    "жалоб": "reports",
    "жалоба": "reports",
    "жалобы": "reports",
}


def _parse_metric(metric_text: str) -> str:
    """Parse metric from Russian text."""
    metric_lower = metric_text.lower().strip()
    for ru, en in METRIC_MAP.items():
        if ru in metric_lower:
            return en
    return "views"


def _parse_threshold(threshold_str: str) -> int:
    """Parse threshold number from string (handles spaces and commas)."""
    cleaned = threshold_str.replace(" ", "").replace(",", "")
    return int(cleaned)


def parse_with_regex(text: str) -> QueryParams | None:
    """
    Try to parse query using regex patterns.

    Args:
        text: User's question

    Returns:
        QueryParams if pattern matched, None otherwise
    """
    text_lower = text.lower()

    for intent_name, pattern in INTENT_PATTERNS:
        match = pattern.search(text)
        if match:
            logger.info("regex_match_found", intent=intent_name)
            groups = match.groupdict()

            if intent_name == "count_videos_total":
                return QueryParams(intent="count_videos_total", confidence=0.95)

            elif intent_name == "count_videos_by_creator_date":
                creator_id = sanitize_uuid(groups.get("creator_id", ""))
                date_range_text = groups.get("date_range", "")
                date_from, date_to = parse_date_range(date_range_text)

                if date_from and date_to:
                    return QueryParams(
                        intent="count_videos_by_creator_date",
                        creator_id=creator_id,
                        date_from=date_from,
                        date_to=date_to,
                        confidence=0.90,
                    )

            elif intent_name == "count_videos_by_views":
                threshold_str = groups.get("threshold", "0")
                threshold = _parse_threshold(threshold_str)
                return QueryParams(
                    intent="count_videos_by_views",
                    views_threshold=threshold,
                    confidence=0.92,
                )

            elif intent_name == "sum_delta_by_date":
                metric = _parse_metric(groups.get("metric", "просмотров"))
                date_text = groups.get("date", "")
                target_date = parse_russian_date(date_text)
                if target_date:
                    return QueryParams(
                        intent="sum_delta_by_date",
                        metric=metric,
                        date=target_date,
                        confidence=0.88,
                    )

            elif intent_name == "count_distinct_active":
                metric = _parse_metric(groups.get("metric", "просмотры"))
                date_text = groups.get("date", "")
                target_date = parse_russian_date(date_text)
                if target_date:
                    return QueryParams(
                        intent="count_distinct_active",
                        metric=metric,
                        date=target_date,
                        confidence=0.88,
                    )

    return None


async def parse_query(
    text: str,
    llm_client: Any | None = None,
) -> QueryParams:
    """
    Parse natural language query to structured parameters.

    Uses regex-first approach with LLM fallback.

    Args:
        text: User's question
        llm_client: Optional LLM client for fallback

    Returns:
        QueryParams with extracted intent and parameters

    Raises:
        NLProcessingError: If parsing fails completely
    """
    # Try regex first (deterministic, no hallucinations)
    regex_result = parse_with_regex(text)
    if regex_result:
        return regex_result

    # Fallback to LLM
    if llm_client:
        try:
            logger.info("falling_back_to_llm")
            llm_result = await llm_client.extract_params(text)

            intent = llm_result.get("intent", "unknown")
            params = llm_result.get("params", {})
            confidence = llm_result.get("confidence", 0.5)

            # Map LLM response to QueryParams
            return QueryParams(
                intent=intent,  # type: ignore
                creator_id=params.get("creator_id"),
                date_from=(
                    date.fromisoformat(params["date_from"])
                    if params.get("date_from")
                    else None
                ),
                date_to=(
                    date.fromisoformat(params["date_to"])
                    if params.get("date_to")
                    else None
                ),
                date=(
                    date.fromisoformat(params["date"])
                    if params.get("date")
                    else None
                ),
                views_threshold=params.get("views_threshold"),
                metric=params.get("metric", "views"),
                confidence=confidence,
            )

        except Exception as e:
            logger.warning("llm_fallback_failed", error=str(e))

    # If all else fails
    raise NLProcessingError(
        f"Не удалось распознать запрос: {text[:100]}",
        code="NL_PARSE_FAILED",
    )
