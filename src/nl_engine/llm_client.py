"""Async LLM client for natural language parsing."""

from typing import Any

import structlog
from openai import AsyncOpenAI

from config.settings import Settings
from src.core.exceptions import NLProcessingError

logger = structlog.get_logger()


class LLMClient:
    """Async client for LLM API with retry logic."""

    def __init__(self, settings: Settings):
        """
        Initialize LLM client.

        Args:
            settings: Application settings with API key
        """
        if not settings.openai_api_key:
            raise NLProcessingError(
                "LLM API key not configured",
                code="LLM_NOT_CONFIGURED",
            )

        self.client = AsyncOpenAI(api_key=settings.openai_api_key)
        self.model = settings.llm_model
        self.timeout = settings.llm_timeout
        self.max_retries = settings.llm_max_retries

    async def extract_params(self, user_question: str) -> dict[str, Any]:
        """
        Extract query parameters from user question using LLM.

        Args:
            user_question: User's natural language question

        Returns:
            Dict with intent, params, and confidence

        Raises:
            NLProcessingError: If LLM call fails
        """
        from src.nl_engine.prompts import SYSTEM_PROMPT

        prompt = f"{SYSTEM_PROMPT} {user_question}"
        return await self._call_llm(prompt)

    async def extract_params_with_prompt(
        self,
        prompt: str,
        response_format: str = "json",
    ) -> dict[str, Any]:
        """
        Extract parameters using custom prompt.

        Args:
            prompt: Full prompt to send to LLM
            response_format: Expected format ("json" or "text")

        Returns:
            Dict with extracted parameters

        Raises:
            NLProcessingError: If LLM call fails
        """
        return await self._call_llm(prompt, response_format)

    async def _call_llm(
        self,
        prompt: str,
        response_format: str = "json",
    ) -> dict[str, Any]:
        """
        Internal LLM call method with retry logic.

        Args:
            prompt: Prompt to send
            response_format: Expected format

        Returns:
            Parsed response

        Raises:
            NLProcessingError: If call fails
        """

        for attempt in range(self.max_retries):
            try:
                response = await self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": "You are a JSON API. Return only valid JSON."},
                        {"role": "user", "content": prompt},
                    ],
                    temperature=0.1,
                    max_tokens=500,
                    timeout=self.timeout,
                )

                content = response.choices[0].message.content
                if not content:
                    raise NLProcessingError(
                        "Empty LLM response",
                        code="LLM_EMPTY_RESPONSE",
                    )

                # Clean markdown formatting if present
                content = content.strip()
                if content.startswith("```json"):
                    content = content[7:]
                if content.startswith("```"):
                    content = content[3:]
                if content.endswith("```"):
                    content = content[:-3]
                content = content.strip()

                # Remove surrounding quotes if present (some APIs return quoted JSON)
                if content.startswith('"') and content.endswith('"'):
                    content = content[1:-1]

                # Parse JSON response
                import json

                logger.debug("llm_raw_response", content=content[:200])

                result = json.loads(content)

                # Validate required fields based on response type
                if response_format == "json" and "intent" not in result and "sql" not in result:
                    raise NLProcessingError(
                        "LLM response missing required fields",
                        code="LLM_INVALID_RESPONSE",
                    )

                logger.info(
                    "llm_extraction_success",
                    intent=result.get("intent"),
                    sql=result.get("sql"),
                    confidence=result.get("confidence", 0),
                )

                return result

            except json.JSONDecodeError as e:
                logger.warning(
                    "llm_invalid_json",
                    attempt=attempt,
                    error=str(e),
                )
                if attempt == self.max_retries - 1:
                    raise NLProcessingError(
                        f"Failed to parse LLM response: {e}",
                        code="LLM_PARSE_ERROR",
                    )

            except Exception as e:
                logger.warning(
                    "llm_call_failed",
                    attempt=attempt,
                    error=str(e),
                )
                if attempt == self.max_retries - 1:
                    raise NLProcessingError(
                        f"LLM call failed after {self.max_retries} attempts: {e}",
                        code="LLM_CALL_FAILED",
                    )

        # Should not reach here, but just in case
        raise NLProcessingError(
            "Unexpected LLM error",
            code="LLM_UNEXPECTED_ERROR",
        )
