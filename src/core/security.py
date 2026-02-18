"""Security utilities for SQL injection prevention."""

import re

# Запрещённые SQL паттерны
FORBIDDEN_SQL_PATTERNS = [
    r";\s*DROP\s+",
    r";\s*DELETE\s+",
    r";\s*UPDATE\s+(?!set\s+timezone)",  # Разрешить SET TIMEZONE
    r";\s*INSERT\s+",
    r";\s*ALTER\s+",
    r";\s*CREATE\s+",
    r";\s*TRUNCATE\s+",
    r"--",
    r"/\*.*\*/",
    r"\bEXEC\s*\(",
    r"\bEXECUTE\s+",
]


def validate_sql_query(query: str) -> bool:
    """
    Проверка SQL запроса на запрещённые паттерны.

    Args:
        query: SQL query string

    Returns:
        True если запрос безопасен, False если обнаружены подозрительные паттерны
    """
    query_upper = query.upper()
    for pattern in FORBIDDEN_SQL_PATTERNS:
        if re.search(pattern, query_upper, re.IGNORECASE):
            return False
    return True


def sanitize_uuid(value: str) -> str:
    """
    Извлечение только hex-символов из UUID.

    Args:
        value: Исходная строка

    Returns:
        Строка содержащая только первые 32 hex-символа
    """
    return "".join(c for c in value.lower() if c in "0123456789abcdef")[:32]


def validate_metric(metric: str) -> bool:
    """
    Проверка имени метрики на допустимость.

    Args:
        metric: Имя метрики

    Returns:
        True если метрика допустима
    """
    allowed_metrics = {"views", "likes", "comments", "reports"}
    return metric.lower() in allowed_metrics


def get_metric_columns(metric: str) -> tuple[str, str]:
    """
    Получить имена колонок для метрики.

    Args:
        metric: Имя метрики (views, likes, comments, reports)

    Returns:
        Кортеж (count_column, delta_column)
    """
    columns = {
        "views": ("views_count", "delta_views_count"),
        "likes": ("likes_count", "delta_likes_count"),
        "comments": ("comments_count", "delta_comments_count"),
        "reports": ("reports_count", "delta_reports_count"),
    }
    return columns.get(metric.lower(), ("views_count", "delta_views_count"))
