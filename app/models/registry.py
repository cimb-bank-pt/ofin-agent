"""Central LiteLLM client.

Every model call from this agent goes through the aix-infra-litellm proxy
(ADR 2). `adk_model()` returns an ADK `LiteLlm` model object for the agent.
"""

from google.adk.models.lite_llm import LiteLlm

from app.config import settings


class ModelRegistry:
    @property
    def api_base(self) -> str:
        return settings.LITELLM_BASE_URL.rstrip("/") + "/v1"

    def adk_model(self, model: str | None = None) -> LiteLlm:
        """Return an ADK model that routes through the LiteLLM proxy.

        The `openai/` prefix tells LiteLLM (client side) to speak the OpenAI
        protocol to `api_base`. The proxy maps the model name (for example
        `gemini-3.5-flash-sg`) to the real Vertex AI model.
        """
        alias = model or settings.DEFAULT_MODEL
        return LiteLlm(
            model=f"openai/{alias}",
            api_base=self.api_base,
            api_key=settings.LITELLM_API_KEY or "missing-key",
            timeout=settings.LLM_TIMEOUT_SECONDS,
            # Client-side retries for gateway 5xx (for example the empty-
            # candidate IndexError seen on 24 Nov 2026).
            num_retries=2,
        )


model_registry = ModelRegistry()
