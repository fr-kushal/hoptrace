"""
HopTrace Provider Factory
Single point of provider selection based on LLM_PROVIDER environment variable.
No code outside this module imports concrete provider classes.
"""

from __future__ import annotations

from functools import lru_cache

from backend.core.config import settings
from backend.core.logging import get_logger
from backend.providers.base import BaseLLMProvider, ProviderType

logger = get_logger(__name__)

# Registry mapping — only populated here
_PROVIDER_REGISTRY: dict[ProviderType, type[BaseLLMProvider]] = {}


def _register_providers() -> None:
    """Lazy-register all providers to avoid circular imports."""
    global _PROVIDER_REGISTRY
    if _PROVIDER_REGISTRY:
        return

    from backend.providers.mock_provider import MockLLMProvider
    from backend.providers.openai_provider import OpenAIProvider
    from backend.providers.claude_provider import ClaudeProvider
    from backend.providers.gemini_provider import GeminiProvider
    from backend.providers.ollama_provider import OllamaProvider

    _PROVIDER_REGISTRY = {
        ProviderType.MOCK: MockLLMProvider,
        ProviderType.OPENAI: OpenAIProvider,
        ProviderType.CLAUDE: ClaudeProvider,
        ProviderType.GEMINI: GeminiProvider,
        ProviderType.OLLAMA: OllamaProvider,
    }


@lru_cache(maxsize=8)
def get_provider(
    provider_name: str | None = None,
) -> BaseLLMProvider:
    """
    Return a provider instance for the given provider name.
    Defaults to LLM_PROVIDER environment variable.
    Uses lru_cache to return the same instance per provider type.
    """
    _register_providers()

    name = provider_name or settings.LLM_PROVIDER
    try:
        provider_type = ProviderType(name)
    except ValueError:
        logger.warning(
            "unknown_provider_falling_back_to_mock",
            requested=name,
        )
        provider_type = ProviderType.MOCK

    provider_class = _PROVIDER_REGISTRY.get(provider_type)
    if provider_class is None:
        raise ValueError(f"No provider registered for: {provider_type}")

    instance = provider_class()
    logger.info(
        "provider_instantiated",
        provider=provider_type.value,
        model=instance.model_name,
    )
    return instance


def get_all_provider_types() -> list[str]:
    """Return all registered provider type names."""
    _register_providers()
    return [pt.value for pt in _PROVIDER_REGISTRY.keys()]


async def get_provider_status() -> dict[str, dict[str, bool | str]]:
    """Check health of all providers."""
    _register_providers()
    status: dict[str, dict[str, bool | str]] = {}
    for provider_type, provider_class in _PROVIDER_REGISTRY.items():
        try:
            instance = provider_class()
            is_healthy = await instance.health_check()
            status[provider_type.value] = {
                "healthy": is_healthy,
                "model": instance.model_name,
                "provider": provider_type.value,
            }
        except Exception as exc:
            status[provider_type.value] = {
                "healthy": False,
                "model": "unknown",
                "error": str(exc),
            }
    return status
