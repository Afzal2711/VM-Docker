"""Gemini LLM client shared across the application."""

import asyncio
import logging
import time
from functools import lru_cache
from typing import TypeVar

from google import genai
from google.genai import errors, types
from pydantic import BaseModel, ValidationError

from config import settings

logger = logging.getLogger(__name__)

SchemaT = TypeVar("SchemaT", bound=BaseModel)

RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
MAX_RETRY_WAIT_SECONDS = 60


class LLMError(RuntimeError):
    pass


def _suggested_retry_delay(exc: errors.APIError) -> float | None:
    """Seconds from the RetryInfo detail Gemini attaches to quota errors (e.g. "52535s"), if present."""
    details = (exc.details or {}).get("error", {}).get("details", []) if isinstance(exc.details, dict) else []
    for detail in details:
        if str(detail.get("@type", "")).endswith("RetryInfo"):
            try:
                return float(str(detail.get("retryDelay", "")).rstrip("s"))
            except ValueError:
                return None
    return None


class GeminiLLM:
    def __init__(self, api_key: str, model: str, temperature: float = 0.2, max_retries: int = 4):
        self.model = model
        self.temperature = temperature
        self.max_retries = max_retries
        self._client = (
            genai.Client(api_key=api_key, http_options=types.HttpOptions(api_version="v1beta")) if api_key else None
        )

    @property
    def available(self) -> bool:
        return self._client is not None

    async def generate_text(self, prompt: str, system_instruction: str | None = None) -> str:
        response = await self._generate([prompt], self._config(system_instruction))
        return response.text or ""

    async def generate_json(
        self,
        prompt: str,
        schema: type[SchemaT],
        system_instruction: str | None = None,
    ) -> SchemaT:
        response = await self._generate([prompt], self._config(system_instruction, schema))
        return self._parse(response, schema)

    async def generate_with_files(
        self,
        prompt: str,
        files: list[tuple[bytes, str]],
        schema: type[SchemaT] | None = None,
        system_instruction: str | None = None,
    ) -> SchemaT | str:
        contents = [types.Part.from_bytes(data=data, mime_type=mime_type) for data, mime_type in files]
        contents.append(prompt)
        response = await self._generate(contents, self._config(system_instruction, schema))
        return self._parse(response, schema) if schema else response.text or ""

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aio.aclose()

    def _config(self, system_instruction: str | None, schema: type[BaseModel] | None = None) -> types.GenerateContentConfig:
        return types.GenerateContentConfig(
            temperature=self.temperature,
            system_instruction=system_instruction,
            response_mime_type="application/json" if schema else None,
            response_schema=schema,
        )

    async def _generate(self, contents: list, config: types.GenerateContentConfig) -> types.GenerateContentResponse:
        if self._client is None:
            raise LLMError("GEMINI_API_KEY is not set")

        for attempt in range(self.max_retries + 1):
            started = time.perf_counter()
            try:
                response = await self._client.aio.models.generate_content(model=self.model, contents=contents, config=config)
                usage = response.usage_metadata
                logger.info(
                    "Gemini %s call (%s) took %.0f ms; tokens in=%s out=%s",
                    self.model,
                    config.response_schema.__name__ if isinstance(config.response_schema, type) else "text",
                    (time.perf_counter() - started) * 1000,
                    getattr(usage, "prompt_token_count", "?"),
                    getattr(usage, "candidates_token_count", "?"),
                )
                return response
            except errors.APIError as exc:
                logger.warning(
                    "Gemini %s call failed after %.0f ms with %s", self.model, (time.perf_counter() - started) * 1000, exc.code
                )
                suggested = _suggested_retry_delay(exc)
                if suggested is not None and suggested > MAX_RETRY_WAIT_SECONDS:
                    raise LLMError(
                        f"Gemini quota exhausted for {self.model}; it resets in about {suggested / 3600:.1f} h ({exc.message})"
                    ) from exc
                if exc.code not in RETRYABLE_STATUS_CODES or attempt == self.max_retries:
                    raise LLMError(f"Gemini request failed ({exc.code}): {exc.message}") from exc
                delay = max(2 ** attempt, suggested or 0)
                logger.warning("Gemini returned %s, retrying in %ss (attempt %s/%s)", exc.code, delay, attempt + 1, self.max_retries)
                await asyncio.sleep(delay)
        raise AssertionError("unreachable")

    @staticmethod
    def _parse(response: types.GenerateContentResponse, schema: type[SchemaT]) -> SchemaT:
        if isinstance(response.parsed, schema):
            return response.parsed
        try:
            return schema.model_validate_json(response.text or "")
        except ValidationError as exc:
            raise LLMError(f"Gemini response did not match {schema.__name__}: {exc}") from exc


@lru_cache(maxsize=1)
def get_llm() -> GeminiLLM:
    return GeminiLLM(settings.gemini_api_key, settings.gemini_model, settings.gemini_temperature)
