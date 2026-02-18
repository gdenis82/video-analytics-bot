"""LLM SQL generator for advanced queries."""

from dataclasses import dataclass
from typing import Any, Optional

import structlog

from src.core.exceptions import NLProcessingError
from src.core.security import validate_sql_query

logger = structlog.get_logger()


@dataclass
class SQLQuery:
    """Generated SQL query with parameters."""

    sql: str
    params: list[Any]
    explanation: str
    is_safe: bool = True


async def generate_sql_query(
    text: str,
    llm_client: Any,
) -> SQLQuery:
    """
    Generate SQL query from natural language using LLM.

    Args:
        text: User's question
        llm_client: LLM client for SQL generation

    Returns:
        SQLQuery with generated SQL and parameters

    Raises:
        NLProcessingError: If generation fails or SQL is unsafe
    """
    from src.nl_engine.prompts import LLM_SQL_PROMPT

    if not llm_client:
        raise NLProcessingError(
            "LLM client required for SQL generation",
            code="LLM_NOT_AVAILABLE",
        )

    try:
        # Build prompt with user question
        prompt = f"{LLM_SQL_PROMPT}\n{text}"

        # Call LLM to generate SQL
        llm_result = await llm_client.extract_params_with_prompt(
            prompt,
            response_format="json",
        )

        logger.info("llm_sql_raw_result", result=llm_result)

        # Handle string response
        if isinstance(llm_result, str):
            import json
            try:
                llm_result = json.loads(llm_result)
            except json.JSONDecodeError as je:
                logger.error("llm_sql_string_parse_error", error=str(je))
                raise NLProcessingError(
                    "Failed to parse LLM SQL response",
                    code="LLM_SQL_PARSE_ERROR",
                )

        # Extract SQL and params
        sql = llm_result.get("sql", "")
        params = llm_result.get("params", [])
        explanation = llm_result.get("explanation", "LLM generated query")

        if not sql:
            raise NLProcessingError(
                "LLM did not generate SQL query",
                code="LLM_SQL_EMPTY",
            )

        # Validate SQL safety
        if not validate_sql_query(sql):
            logger.error("llm_sql_unsafe", sql=sql[:200])
            raise NLProcessingError(
                "Generated unsafe SQL query",
                code="LLM_SQL_UNSAFE",
            )

        # Additional validation: only SELECT allowed
        sql_upper = sql.strip().upper()
        if not sql_upper.startswith("SELECT"):
            logger.error("llm_sql_not_select", sql=sql[:200])
            raise NLProcessingError(
                "Only SELECT queries are allowed",
                code="LLM_SQL_NOT_SELECT",
            )

        logger.info(
            "llm_sql_generated",
            sql=sql[:200],
            params_count=len(params),
            explanation=explanation[:100],
        )

        return SQLQuery(
            sql=sql,
            params=params,
            explanation=explanation,
            is_safe=True,
        )

    except NLProcessingError:
        raise
    except Exception as e:
        logger.warning("llm_sql_generation_failed", error=str(e))
        raise NLProcessingError(
            f"Failed to generate SQL: {str(e)[:100]}",
            code="LLM_SQL_GENERATION_FAILED",
        )
