"""
HopTrace LLM Provider Layer
Abstract base class and shared schemas for all LLM providers.
No code outside this package may depend on provider implementations.
Provider selection is exclusively via LLM_PROVIDER environment variable.
"""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from enum import Enum
from typing import Any, AsyncGenerator

from pydantic import BaseModel, Field


# ── Enums ─────────────────────────────────────────────────────────────────────
class ProviderType(str, Enum):
    MOCK = "mock"
    OPENAI = "openai"
    CLAUDE = "claude"
    GEMINI = "gemini"
    OLLAMA = "ollama"


class HopType(str, Enum):
    PREMISE = "premise"
    REASONING = "reasoning"
    INFERENCE = "inference"
    CONCLUSION = "conclusion"
    EVIDENCE = "evidence"


# ── Shared Schemas ────────────────────────────────────────────────────────────
class EmbeddingVector(BaseModel):
    values: list[float] = Field(default_factory=list)
    dimension: int = 0
    model: str = ""


class ReasoningHopSchema(BaseModel):
    hop_id: str = Field(default_factory=lambda: f"hop_{uuid.uuid4().hex[:8]}")
    hop_index: int = 0
    statement: str = ""
    evidence: str = ""
    citations: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0, default=0.8)
    dependency_ids: list[str] = Field(default_factory=list)
    hop_type: HopType = HopType.REASONING
    semantic_embedding: list[float] = Field(default_factory=list)
    hallucination_candidates: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class LLMResponse(BaseModel):
    """Unified response schema across all LLM providers."""

    provider: ProviderType
    model: str
    question: str
    reasoning_hops: list[ReasoningHopSchema] = Field(default_factory=list)
    final_answer: str = ""
    raw_response: str = ""
    confidence: float = Field(ge=0.0, le=1.0, default=0.0)
    token_count_input: int = 0
    token_count_output: int = 0
    cost_usd: float = 0.0
    latency_ms: float = 0.0
    structured_evidence: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)


class LLMStreamChunk(BaseModel):
    """Streaming chunk from provider."""

    chunk_type: str = "content"  # content | hop | done | error
    content: str = ""
    hop: ReasoningHopSchema | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ProviderCapabilities(BaseModel):
    supports_streaming: bool = True
    supports_embeddings: bool = False
    supports_function_calling: bool = False
    max_context_length: int = 8192
    supports_system_prompt: bool = True


# ── Abstract Base ─────────────────────────────────────────────────────────────
class BaseLLMProvider(ABC):
    """
    Abstract base for all LLM providers.
    Every provider must implement generate() and stream().
    No consumer code may import concrete provider classes directly.
    """

    def __init__(self, config: dict[str, Any] | None = None) -> None:
        self.config: dict[str, Any] = config or {}

    @property
    @abstractmethod
    def provider_type(self) -> ProviderType:
        """Identify this provider."""
        ...

    @property
    @abstractmethod
    def model_name(self) -> str:
        """The model identifier being used."""
        ...

    @property
    def capabilities(self) -> ProviderCapabilities:
        """Provider capabilities. Subclasses may override."""
        return ProviderCapabilities()

    @abstractmethod
    async def generate(self, question: str, context: str = "") -> LLMResponse:
        """
        Generate a complete multi-hop reasoning response.
        Must return LLMResponse with all fields populated.
        """
        ...

    @abstractmethod
    async def stream(
        self, question: str, context: str = ""
    ) -> AsyncGenerator[LLMStreamChunk, None]:
        """
        Stream reasoning hops as they are generated.
        Must yield LLMStreamChunk objects.
        """
        ...

    @abstractmethod
    async def health_check(self) -> bool:
        """Verify provider connectivity."""
        ...

    def _make_system_prompt(self) -> str:
        """Standard system prompt for multi-hop reasoning."""
        return """You are an expert multi-hop reasoning system designed to answer complex questions.

Your reasoning must follow this structured format:

For each reasoning hop:
- STATE a clear atomic claim or inference
- CITE your evidence sources
- QUANTIFY your confidence (0.0 - 1.0)
- IDENTIFY which previous hops this depends on
- FLAG any claims that may be hallucinated or uncertain

Structure your response as structured reasoning chains, not prose.
Be precise, factual, and traceable.
"""

    def _estimate_cost(self, input_tokens: int, output_tokens: int) -> float:
        """Default cost estimation (overridden by specific providers)."""
        return 0.0
