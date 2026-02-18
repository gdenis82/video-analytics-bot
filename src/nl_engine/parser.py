"""Natural Language parser - deprecated. Use llm_sql instead."""

# Этот модуль устарел, но QueryParams используется в тестах.
# Все запросы теперь обрабатываются через llm_sql.generate_sql_query()

from dataclasses import dataclass
from datetime import date
from typing import Literal, Optional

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
    """Parsed query parameters (deprecated, kept for tests)."""

    intent: IntentType
    creator_id: Optional[str] = None
    date_from: Optional[date] = None
    date_to: Optional[date] = None
    date: Optional[date] = None
    views_threshold: Optional[int] = None
    metric: str = "views"
    confidence: float = 1.0
