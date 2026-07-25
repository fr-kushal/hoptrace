"""
HopTrace Ollama Provider
Multi-hop reasoning via local Ollama models.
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

OLLAMA_PROMPT_TEMPLATE = """<|system|>
You are an expert multi-hop reasoning system. Analyze questions step by step.
Output your reasoning as a JSON object with this exact structure:
{{
  "reasoning_hops": [
    {{
      "hop_id": "hop_1",
      "hop_index": 0,
      "statement": "your atomic claim",
      "evidence": "supporting evidence",
      "citations": ["source"],
      "confidence": 0.85,
      "dependency_ids": [],
      "hop_type": "premise",
      "hallucination_candidates": []
    }}
  ],
  "final_answer": "your answer",
  "overall_confidence": 0.8
}}
<|user|>
Question: {question}
Context: {context}
<|assistant|>"""


class OllamaProvider(BaseLLMProvider):
    """Ollama local model provider for offline/private multi-hop reasoning."""

    def __init__(self, config: dict[str, Any] | None = None) -> None:
        super().__init__(config)
        self._client: Any = None

    def _get_client(self) -> Any:
        if self._client is None:
            try:
                import ollama
                self._client = ollama.AsyncClient(host=settings.OLLAMA_BASE_URL)
            except ImportError:
                raise RuntimeError("ollama package not installed")
        return self._client

    @property
    def provider_type(self) -> ProviderType:
        return ProviderType.OLLAMA

    @property
    def model_name(self) -> str:
        return settings.OLLAMA_MODEL

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            supports_streaming=True,
            supports_embeddings=True,
            supports_function_calling=False,
            max_context_length=8192,
            supports_system_prompt=True,
        )

    def _parse_json_response(self, text: str) -> tuple[list[ReasoningHopSchema], str, float]:
        """Extract JSON from model output (may contain extra prose)."""
        hops: list[ReasoningHopSchema] = []
        final_answer = ""
        confidence = 0.0

        # Try to extract JSON block
        import re
        match = re.search(r"\{[\s\S]*\}", text)
        if not match:
            return hops, text[:200], 0.5

        try:
            parsed = json.loads(match.group())
            for h in parsed.get("reasoning_hops", []):
                try:
                    hop = ReasoningHopSchema(
                        hop_id=h.get("hop_id", f"hop_{len(hops)+1}"),
                        hop_index=int(h.get("hop_index", len(hops))),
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
                    logger.warning("ollama_hop_parse_error", error=str(exc))
            final_answer = parsed.get("final_answer", "")
            confidence = float(parsed.get("overall_confidence", 0.5))
        except json.JSONDecodeError as exc:
            logger.warning("ollama_json_decode_error", error=str(exc))
            final_answer = text[:300]

        return hops, final_answer, confidence

    async def generate(self, question: str, context: str = "") -> LLMResponse:
        start = time.monotonic()
        client = self._get_client()

        prompt = OLLAMA_PROMPT_TEMPLATE.format(question=question, context=context or "None")

        try:
            response = await client.generate(
                model=self.model_name,
                prompt=prompt,
                options={
                    "temperature": settings.LLM_TEMPERATURE,
                    "num_predict": settings.LLM_MAX_TOKENS,
                },
                format="json",
            )

            raw_text = response.get("response", "")
            hops, final_answer, confidence = self._parse_json_response(raw_text)
            latency_ms = (time.monotonic() - start) * 1000

            # Ollama returns token counts
            input_tokens = response.get("prompt_eval_count", 0)
            output_tokens = response.get("eval_count", 0)

            return LLMResponse(
                provider=ProviderType.OLLAMA,
                model=self.model_name,
                question=question,
                reasoning_hops=hops,
                final_answer=final_answer,
                raw_response=raw_text,
                confidence=confidence,
                token_count_input=input_tokens,
                token_count_output=output_tokens,
                cost_usd=0.0,  # Local model — no cost
                latency_ms=round(latency_ms, 2),
                metadata={"model": self.model_name, "provider": "ollama", "base_url": settings.OLLAMA_BASE_URL},
            )
        except Exception as exc:
            logger.error("ollama_generation_error", error=str(exc))
            raise

    async def stream(
        self, question: str, context: str = ""
    ) -> AsyncGenerator[LLMStreamChunk, None]:
        client = self._get_client()
        prompt = OLLAMA_PROMPT_TEMPLATE.format(question=question, context=context or "None")
        try:
            async for chunk in await client.generate(
                model=self.model_name,
                prompt=prompt,
                stream=True,
            ):
                text = chunk.get("response", "")
                if text:
                    yield LLMStreamChunk(chunk_type="content", content=text)
                if chunk.get("done"):
                    yield LLMStreamChunk(chunk_type="done")
        except Exception as exc:
            yield LLMStreamChunk(chunk_type="error", content=str(exc))

    async def health_check(self) -> bool:
        try:
            client = self._get_client()
            models = await client.list()
            model_names = [m.get("name", "") for m in models.get("models", [])]
            return self.model_name in model_names or len(model_names) > 0
        except Exception:
            return False
