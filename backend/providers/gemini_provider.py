"""
HopTrace Google Gemini Provider
Multi-hop reasoning via Gemini 1.5 Pro with structured output.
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


class GeminiProvider(BaseLLMProvider):
    """Google Gemini provider with structured multi-hop reasoning."""

    def __init__(self, config: dict[str, Any] | None = None) -> None:
        super().__init__(config)
        self._model: Any = None

    def _get_model(self) -> Any:
        if self._model is None:
            try:
                import google.generativeai as genai
                genai.configure(api_key=settings.GOOGLE_API_KEY)
                self._model = genai.GenerativeModel(
                    model_name=settings.GEMINI_MODEL,
                    system_instruction=self._make_system_prompt(),
                    generation_config=genai.GenerationConfig(
                        temperature=settings.LLM_TEMPERATURE,
                        max_output_tokens=settings.LLM_MAX_TOKENS,
                        response_mime_type="application/json",
                    ),
                )
            except ImportError:
                raise RuntimeError("google-generativeai package not installed")
        return self._model

    @property
    def provider_type(self) -> ProviderType:
        return ProviderType.GEMINI

    @property
    def model_name(self) -> str:
        return settings.GEMINI_MODEL

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            supports_streaming=True,
            supports_embeddings=True,
            supports_function_calling=True,
            max_context_length=1000000,
            supports_system_prompt=True,
        )

    def _make_system_prompt(self) -> str:
        return """You are an expert multi-hop reasoning system.
Return your analysis as JSON with this exact structure:
{
  "reasoning_hops": [
    {
      "hop_id": "hop_1",
      "hop_index": 0,
      "statement": "atomic claim",
      "evidence": "supporting evidence",
      "citations": ["source1"],
      "confidence": 0.9,
      "dependency_ids": [],
      "hop_type": "premise|reasoning|inference|conclusion|evidence",
      "hallucination_candidates": ["uncertain claim if any"]
    }
  ],
  "final_answer": "synthesized answer",
  "overall_confidence": 0.85
}
Generate 3-6 hops. Be factual and precise."""

    def _parse_hops(self, raw_hops: list[dict[str, Any]]) -> list[ReasoningHopSchema]:
        hops = []
        for h in raw_hops:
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
                logger.warning("gemini_hop_parse_error", error=str(exc))
        return hops

    async def generate(self, question: str, context: str = "") -> LLMResponse:
        import asyncio
        start = time.monotonic()
        model = self._get_model()

        prompt = (
            f"Question: {question}\n\nContext: {context}\n\n"
            "Provide complete multi-hop reasoning in JSON format."
        )

        try:
            # Gemini's Python SDK is sync; run in executor with 5s timeout
            loop = asyncio.get_event_loop()
            response = await asyncio.wait_for(
                loop.run_in_executor(None, lambda: model.generate_content(prompt)),
                timeout=5.0
            )

            raw_text = response.text or "{}"
            parsed = json.loads(raw_text)
            hops = self._parse_hops(parsed.get("reasoning_hops", []))
            latency_ms = (time.monotonic() - start) * 1000

            # Gemini usage metadata
            usage = getattr(response, "usage_metadata", None)
            input_tokens = getattr(usage, "prompt_token_count", 0) if usage else 0
            output_tokens = getattr(usage, "candidates_token_count", 0) if usage else 0

            return LLMResponse(
                provider=ProviderType.GEMINI,
                model=self.model_name,
                question=question,
                reasoning_hops=hops,
                final_answer=parsed.get("final_answer", ""),
                raw_response=raw_text,
                confidence=float(parsed.get("overall_confidence", 0.0)),
                token_count_input=input_tokens,
                token_count_output=output_tokens,
                cost_usd=self._estimate_cost(input_tokens, output_tokens),
                latency_ms=round(latency_ms, 2),
                metadata={"model": self.model_name, "provider": "gemini"},
            )
        except Exception as exc:
            logger.error("gemini_generation_error", error=str(exc))
            raise

    async def stream(
        self, question: str, context: str = ""
    ) -> AsyncGenerator[LLMStreamChunk, None]:
        import asyncio
        model = self._get_model()
        prompt = f"Question: {question}\nContext: {context}"

        try:
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None, lambda: model.generate_content(prompt, stream=True)
            )
            for chunk in response:
                if chunk.text:
                    yield LLMStreamChunk(chunk_type="content", content=chunk.text)
            yield LLMStreamChunk(chunk_type="done")
        except Exception as exc:
            yield LLMStreamChunk(chunk_type="error", content=str(exc))

    def _estimate_cost(self, input_tokens: int, output_tokens: int) -> float:
        # Gemini 1.5 Pro: $1.25/1M input, $5/1M output (approx)
        return (input_tokens * 0.00000125) + (output_tokens * 0.000005)

    async def health_check(self) -> bool:
        if not settings.GOOGLE_API_KEY:
            return False
        try:
            self._get_model()
            return True
        except Exception:
            return False
