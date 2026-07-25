"""
HopTrace AI Engine
Chain of Thought Generator — Pipeline Stage 2
Generates structured multi-hop chain of thought reasoning from LLM providers.
"""

from __future__ import annotations

import time
from typing import Any

from backend.core.logging import get_logger
from backend.providers.base import LLMResponse, ReasoningHopSchema
from backend.providers.factory import get_provider

logger = get_logger(__name__)


class ChainOfThoughtGenerator:
    """
    Pipeline Stage 2: Chain of Thought Generation.
    Coordinates with LLM provider to generate structured reasoning chains.
    Applies post-processing, validation, and augmentation to raw provider output.
    """

    def __init__(self, provider_name: str | None = None) -> None:
        self.provider = get_provider(provider_name)
        logger.info(
            "cot_generator_initialized",
            provider=self.provider.provider_type.value,
            model=self.provider.model_name,
        )

    async def generate(
        self,
        question: str,
        context: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> LLMResponse:
        """
        Generate full chain of thought for a question.
        Returns validated LLMResponse with all hops populated.
        """
        start = time.monotonic()
        try:
            response = await self.provider.generate(question=question, context=context)
        except Exception as exc:
            err_msg = str(exc)
            logger.warning("provider_generate_error_falling_back_to_mock", error=err_msg)
            from backend.providers.factory import get_provider
            mock_provider = get_provider("mock")
            response = await mock_provider.generate(question=question, context=context)
            
            if "insufficient_quota" in err_msg or "429" in err_msg:
                notice = " [Note: OpenAI API Quota Exceeded ($0 balance). Auto-switched to Mock Provider for demonstration]"
            elif "404" in err_msg or "API key" in err_msg or "not found" in err_msg:
                notice = " [Note: Gemini API Key / Model invalid (requires AIzaSy... key). Auto-switched to Mock Provider]"
            else:
                notice = f" [Note: Provider API Error. Auto-switched to Mock Provider]"
            
            response.final_answer += notice

        response = self._validate_and_augment(response)

        elapsed = (time.monotonic() - start) * 1000
        logger.info(
            "cot_generation_complete",
            hop_count=len(response.reasoning_hops),
            latency_ms=round(elapsed, 2),
            provider=response.provider.value,
        )
        return response

    def _validate_and_augment(self, response: LLMResponse) -> LLMResponse:
        """
        Post-process LLM response:
        - Ensure hop indices are sequential
        - Fill missing hop_ids
        - Clamp confidence to [0, 1]
        - Ensure dependency_ids reference valid hops
        - Compute pairwise dependency graph if missing
        """
        if not response.reasoning_hops:
            return response

        hop_ids = {hop.hop_id for hop in response.reasoning_hops}

        augmented_hops: list[ReasoningHopSchema] = []
        for idx, hop in enumerate(response.reasoning_hops):
            # Normalize index
            hop.hop_index = idx

            # Ensure unique hop_id
            if not hop.hop_id or hop.hop_id == "":
                hop.hop_id = f"hop_{idx + 1}"

            # Clamp confidence
            hop.confidence = max(0.0, min(1.0, hop.confidence))

            # Validate dependency IDs — remove dangling references
            valid_deps = [
                dep for dep in hop.dependency_ids
                if dep in hop_ids and dep != hop.hop_id
            ]

            # Auto-infer sequential dependencies if none specified
            if not valid_deps and idx > 0:
                prev_hop = augmented_hops[idx - 1]
                valid_deps = [prev_hop.hop_id]

            hop.dependency_ids = valid_deps
            augmented_hops.append(hop)

        response.reasoning_hops = augmented_hops

        # Recompute overall confidence
        if augmented_hops:
            response.confidence = round(
                sum(h.confidence for h in augmented_hops) / len(augmented_hops), 3
            )

        return response

    def get_hop_count(self, response: LLMResponse) -> int:
        return len(response.reasoning_hops)

    def get_confidence_distribution(self, response: LLMResponse) -> list[float]:
        return [h.confidence for h in response.reasoning_hops]
