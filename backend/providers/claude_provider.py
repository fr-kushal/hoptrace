"""
HopTrace Anthropic Claude Provider
Multi-hop reasoning via Claude 3.5 Sonnet with XML-structured output.
"""

from __future__ import annotations

import json
import re
import time
import xml.etree.ElementTree as ET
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

CLAUDE_SYSTEM_PROMPT = """You are an expert multi-hop reasoning system.
Analyze complex questions step-by-step and output your reasoning in the following XML format:

<reasoning>
  <hop id="hop_1" index="0" type="premise" confidence="0.95">
    <statement>Your atomic claim here</statement>
    <evidence>Supporting evidence</evidence>
    <citations>source1, source2</citations>
    <dependencies></dependencies>
    <hallucination_risk>low|medium|high</hallucination_risk>
    <hallucination_candidates>Any uncertain claims</hallucination_candidates>
  </hop>
  <!-- more hops -->
  <final_answer>Your synthesized answer</final_answer>
  <overall_confidence>0.85</overall_confidence>
</reasoning>

Generate 3-6 reasoning hops. Be precise and factual."""


class ClaudeProvider(BaseLLMProvider):
    """Anthropic Claude provider with XML-structured multi-hop reasoning."""

    def __init__(self, config: dict[str, Any] | None = None) -> None:
        super().__init__(config)
        self._client: Any = None

    def _get_client(self) -> Any:
        if self._client is None:
            try:
                import anthropic
                self._client = anthropic.AsyncAnthropic(
                    api_key=settings.ANTHROPIC_API_KEY,
                    timeout=settings.LLM_TIMEOUT,
                )
            except ImportError:
                raise RuntimeError("anthropic package not installed")
        return self._client

    @property
    def provider_type(self) -> ProviderType:
        return ProviderType.CLAUDE

    @property
    def model_name(self) -> str:
        return settings.CLAUDE_MODEL

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            supports_streaming=True,
            supports_embeddings=False,
            supports_function_calling=True,
            max_context_length=200000,
            supports_system_prompt=True,
        )

    def _parse_xml_response(self, xml_text: str) -> tuple[list[ReasoningHopSchema], str, float]:
        """Parse Claude's XML response into structured hops."""
        hops: list[ReasoningHopSchema] = []
        final_answer = ""
        overall_confidence = 0.0

        try:
            # Extract XML block
            match = re.search(r"<reasoning>.*?</reasoning>", xml_text, re.DOTALL)
            if not match:
                return hops, xml_text, 0.5

            root = ET.fromstring(match.group())

            for hop_el in root.findall("hop"):
                hop_id = hop_el.get("id", f"hop_{len(hops) + 1}")
                hop_index = int(hop_el.get("index", len(hops)))
                hop_type_str = hop_el.get("type", "reasoning")
                confidence = float(hop_el.get("confidence", "0.5"))

                statement = hop_el.findtext("statement", "")
                evidence = hop_el.findtext("evidence", "")
                citations_text = hop_el.findtext("citations", "")
                deps_text = hop_el.findtext("dependencies", "")
                hall_cands_text = hop_el.findtext("hallucination_candidates", "")

                citations = [c.strip() for c in citations_text.split(",") if c.strip()]
                deps = [d.strip() for d in deps_text.split(",") if d.strip()]
                hall_cands = [h.strip() for h in hall_cands_text.split(",") if h.strip()]

                try:
                    hop_type = HopType(hop_type_str)
                except ValueError:
                    hop_type = HopType.REASONING

                hops.append(
                    ReasoningHopSchema(
                        hop_id=hop_id,
                        hop_index=hop_index,
                        statement=statement,
                        evidence=evidence,
                        citations=citations,
                        confidence=confidence,
                        dependency_ids=deps,
                        hop_type=hop_type,
                        hallucination_candidates=hall_cands,
                    )
                )

            final_el = root.find("final_answer")
            if final_el is not None and final_el.text:
                final_answer = final_el.text.strip()

            conf_el = root.find("overall_confidence")
            if conf_el is not None and conf_el.text:
                overall_confidence = float(conf_el.text.strip())

        except Exception as exc:
            logger.warning("claude_xml_parse_error", error=str(exc))
            # Fallback: extract any structured content
            final_answer = xml_text[:500]

        return hops, final_answer, overall_confidence

    async def generate(self, question: str, context: str = "") -> LLMResponse:
        start = time.monotonic()
        client = self._get_client()

        user_content = (
            f"Question: {question}\n\n"
            f"Context: {context}\n\n"
            "Analyze step-by-step and provide your XML-structured reasoning."
        )

        try:
            response = await client.messages.create(
                model=self.model_name,
                max_tokens=settings.LLM_MAX_TOKENS,
                temperature=settings.LLM_TEMPERATURE,
                system=CLAUDE_SYSTEM_PROMPT,
                messages=[{"role": "user", "content": user_content}],
            )

            raw_text = response.content[0].text if response.content else ""
            hops, final_answer, confidence = self._parse_xml_response(raw_text)
            latency_ms = (time.monotonic() - start) * 1000

            input_tokens = response.usage.input_tokens if response.usage else 0
            output_tokens = response.usage.output_tokens if response.usage else 0
            cost = self._estimate_cost(input_tokens, output_tokens)

            return LLMResponse(
                provider=ProviderType.CLAUDE,
                model=self.model_name,
                question=question,
                reasoning_hops=hops,
                final_answer=final_answer,
                raw_response=raw_text,
                confidence=confidence,
                token_count_input=input_tokens,
                token_count_output=output_tokens,
                cost_usd=cost,
                latency_ms=round(latency_ms, 2),
                metadata={"model": self.model_name, "provider": "claude"},
            )
        except Exception as exc:
            logger.error("claude_generation_error", error=str(exc))
            raise

    async def stream(
        self, question: str, context: str = ""
    ) -> AsyncGenerator[LLMStreamChunk, None]:
        client = self._get_client()
        try:
            async with client.messages.stream(
                model=self.model_name,
                max_tokens=settings.LLM_MAX_TOKENS,
                system=CLAUDE_SYSTEM_PROMPT,
                messages=[{"role": "user", "content": f"Question: {question}\nContext: {context}"}],
            ) as stream:
                async for text in stream.text_stream:
                    yield LLMStreamChunk(chunk_type="content", content=text)
            yield LLMStreamChunk(chunk_type="done")
        except Exception as exc:
            yield LLMStreamChunk(chunk_type="error", content=str(exc))

    def _estimate_cost(self, input_tokens: int, output_tokens: int) -> float:
        # Claude 3.5 Sonnet: $3/1M input, $15/1M output
        return (input_tokens * 0.000003) + (output_tokens * 0.000015)

    async def health_check(self) -> bool:
        if not settings.ANTHROPIC_API_KEY:
            return False
        try:
            client = self._get_client()
            # Minimal ping
            response = await client.messages.create(
                model=self.model_name,
                max_tokens=10,
                messages=[{"role": "user", "content": "ping"}],
            )
            return response is not None
        except Exception:
            return False
