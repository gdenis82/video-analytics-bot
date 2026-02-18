"""Natural Language parser using LLM only."""

from dataclasses import dataclass
from datetime import date
from typing import Any, Literal, Optional

import structlog

from src.core.exceptions import NLProcessingError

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


async def parse_query(
    text: str,
    llm_client: Any,
) -> QueryParams:
    """
    Parse natural language query using LLM.

    Args:
        text: User's question
        llm_client: LLM client for parsing

    Returns:
        QueryParams with extracted intent and parameters

    Raises:
        NLProcessingError: If parsing fails
    """
    if not llm_client:
        raise NLProcessingError(
            "LLM client required for parsing",
            code="LLM_NOT_AVAILABLE",
        )

    try:
        # Call LLM to extract parameters
        llm_result = await llm_client.extract_params(text)

        logger.info("llm_raw_result", result_type=type(llm_result).__name__, result=str(llm_result)[:500])

        # Handle case where LLM returns a string instead of dict
        if isinstance(llm_result, str):
            import json
            try:
                llm_result = json.loads(llm_result)
                logger.info("llm_parsed_string", result=llm_result)
            except json.JSONDecodeError as je:
                logger.error("llm_string_parse_error", error=str(je), content=llm_result[:200])
                raise

        intent = llm_result.get("intent", "unknown")
        params = llm_result.get("params", {})
        confidence = llm_result.get("confidence", 0.5)

        logger.info(
            "llm_parsing_success",
            intent=intent,
            confidence=confidence,
        )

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
        logger.warning("llm_parsing_failed", error=str(e))
        raise NLProcessingError(
            f"Не удалось распознать запрос: {text[:100]}",
            code="NL_PARSE_FAILED",
        )
