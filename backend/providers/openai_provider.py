"""
HopTrace OpenAI Provider
Multi-hop reasoning via GPT-4o with structured JSON output.
"""

from __future__ import annotations

import json
import time
from typing import Any, AsyncGenerator

from backend.providers.base import (
    BaseLLMProvider,
    HopType,
    LLMResponse,
    LLMStreamChunk,
    ProviderCapabilities,
    ProviderType,
    ReasoningHopSchema,
)
from backend.core.config import settings
from backend.core.logging import get_logger

logger = get_logger(__name__)

OPENAI_REASONING_SCHEMA = {
    "type": "object",
    "properties": {
        "reasoning_hops": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "hop_id": {"type": "string"},
                    "hop_index": {"type": "integer"},
                    "statement": {"type": "string"},
                    "evidence": {"type": "string"},
                    "citations": {"type": "array", "items": {"type": "string"}},
                    "confidence": {"type": "number"},
                    "dependency_ids": {"type": "array", "items": {"type": "string"}},
                    "hop_type": {"type": "string", "enum": ["premise", "reasoning", "inference", "conclusion", "evidence"]},
                    "hallucination_candidates": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["hop_id", "hop_index", "statement", "confidence", "hop_type"],
            },
        },
        "final_answer": {"type": "string"},
        "overall_confidence": {"type": "number"},
    },
    "required": ["reasoning_hops", "final_answer"],
}


class OpenAIProvider(BaseLLMProvider):
    """OpenAI GPT-4o provider with structured multi-hop reasoning output."""

    def __init__(self, config: dict[str, Any] | None = None) -> None:
        super().__init__(config)
        self._client: Any = None

    def _get_client(self) -> Any:
        if self._client is None:
            try:
                import openai
                self._client = openai.AsyncOpenAI(
                    api_key=settings.OPENAI_API_KEY,
                    base_url=settings.OPENAI_BASE_URL,
                    timeout=min(float(settings.LLM_TIMEOUT), 10.0),
                )
            except ImportError:
                raise RuntimeError("openai package not installed")
        return self._client

    @property
    def provider_type(self) -> ProviderType:
        return ProviderType.OPENAI

    @property
    def model_name(self) -> str:
        return settings.OPENAI_MODEL

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            supports_streaming=True,
            supports_embeddings=True,
            supports_function_calling=True,
            max_context_length=128000,
            supports_system_prompt=True,
        )

    def _parse_hops(self, raw_hops: list[dict[str, Any]]) -> list[ReasoningHopSchema]:
        hops = []
        for h in raw_hops:
            try:
                hop = ReasoningHopSchema(
                    hop_id=h.get("hop_id", f"hop_{h.get('hop_index', 0)}"),
                    hop_index=h.get("hop_index", 0),
                    statement=h.get("statement", ""),
                    evidence=h.get("evidence", ""),
                    citations=h.get("citations", []),
                    confidence=float(h.get("confidence", 0.5)),
                    dependency_ids=h.get("dependency_ids", []),
                    hop_type=HopType(h.get("hop_type", "reasoning")),
                    hallucination_candidates=h.get("hallucination_candidates", []),
                )
                hops.append(hop)
            except Exception as exc:
                logger.warning("hop_parse_error", error=str(exc), hop=h)
        return hops

    async def generate(self, question: str, context: str = "") -> LLMResponse:
        start = time.monotonic()
        client = self._get_client()

        messages = [
            {"role": "system", "content": self._make_system_prompt()},
            {
                "role": "user",
                "content": (
                    f"Question: {question}\n\n"
                    f"Additional Context: {context}\n\n"
                    "Provide your complete multi-hop reasoning analysis in the specified JSON format."
                ),
            },
        ]

        try:
            import asyncio
            response = await asyncio.wait_for(
                client.chat.completions.create(
                    model=self.model_name,
                    messages=messages,
                    temperature=settings.LLM_TEMPERATURE,
                    max_tokens=settings.LLM_MAX_TOKENS,
                    response_format={"type": "json_schema", "json_schema": {"name": "reasoning", "schema": OPENAI_REASONING_SCHEMA}},
                ),
                timeout=5.0
            )

            content = response.choices[0].message.content or "{}"
            parsed = json.loads(content)
            hops = self._parse_hops(parsed.get("reasoning_hops", []))
            latency_ms = (time.monotonic() - start) * 1000

            input_tokens = response.usage.prompt_tokens if response.usage else 0
            output_tokens = response.usage.completion_tokens if response.usage else 0
            cost = self._estimate_cost(input_tokens, output_tokens)

            return LLMResponse(
                provider=ProviderType.OPENAI,
                model=self.model_name,
                question=question,
                reasoning_hops=hops,
                final_answer=parsed.get("final_answer", ""),
                raw_response=content,
                confidence=float(parsed.get("overall_confidence", 0.0)),
                token_count_input=input_tokens,
                token_count_output=output_tokens,
                cost_usd=cost,
                latency_ms=round(latency_ms, 2),
                metadata={"model": self.model_name, "provider": "openai"},
            )
        except Exception as exc:
            logger.error("openai_generation_error", error=str(exc), question=question[:100])
            raise

    async def stream(
        self, question: str, context: str = ""
    ) -> AsyncGenerator[LLMStreamChunk, None]:
        client = self._get_client()
        messages = [
            {"role": "system", "content": self._make_system_prompt()},
            {"role": "user", "content": f"Question: {question}\nContext: {context}"},
        ]
        try:
            async with client.chat.completions.stream(
                model=self.model_name,
                messages=messages,
                temperature=settings.LLM_TEMPERATURE,
                max_tokens=settings.LLM_MAX_TOKENS,
            ) as stream:
                async for chunk in stream:
                    delta = chunk.choices[0].delta.content if chunk.choices else ""
                    if delta:
                        yield LLMStreamChunk(chunk_type="content", content=delta)
            yield LLMStreamChunk(chunk_type="done")
        except Exception as exc:
            yield LLMStreamChunk(chunk_type="error", content=str(exc))

    def _estimate_cost(self, input_tokens: int, output_tokens: int) -> float:
        # GPT-4o pricing: $2.50/1M input, $10/1M output
        return (input_tokens * 0.0000025) + (output_tokens * 0.00001)

    async def health_check(self) -> bool:
        if not settings.OPENAI_API_KEY:
            return False
        try:
            client = self._get_client()
            models = await client.models.list()
            return models is not None
        except Exception:
            return False
