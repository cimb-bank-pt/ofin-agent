"""Runtime settings for the Ofin agent.

Values come from environment variables (Cloud Run manifest, Secret Manager
injection) or from a local `.env` file. No secret has a default value here.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # Service identity
    APP_NAME: str = "aix-agent-financial-advisor"
    LOG_LEVEL: str = "INFO"

    # Central model gateway (aix-infra-litellm). LITELLM_API_KEY is the agent's
    # own key, from Secret Manager secret `litellm-key-<agent>-<env>` (Terraform).
    LITELLM_BASE_URL: str = "http://localhost:4000"
    LITELLM_API_KEY: str = ""
    DEFAULT_MODEL: str = "gemini-3.5-flash-sg"
    LLM_TIMEOUT_SECONDS: float = 60.0

    # GCP
    PROJECT_ID: str = "devx-cimb-ct-poc"
    LOCATION: str = "asia-southeast2"

    # Vertex AI RAG Engine. Full resource name or the short corpus id.
    # Empty = knowledge base tool reports "not configured".
    # RAG Engine is not available in asia-southeast2 (checked 25 Nov 2026),
    # so the corpus lives in asia-southeast1 (Singapore) by default.
    RAG_CORPUS_ID: str = ""
    RAG_LOCATION: str = "asia-southeast1"
    RAG_TOP_K: int = 3

    # Vertex AI Agent Engine (Reasoning Engine) id for VertexAiSessionService.
    # Empty = in-memory sessions (local dev only, lost on restart).
    AGENT_ENGINE_ID: str = ""

    @property
    def rag_location(self) -> str:
        return self.RAG_LOCATION or self.LOCATION

    @property
    def rag_corpus_name(self) -> str:
        """Return the full RagCorpus resource name, or "" when not set."""
        corpus = self.RAG_CORPUS_ID.strip()
        if not corpus:
            return ""
        if corpus.startswith("projects/"):
            return corpus
        corpus = corpus.removeprefix("ragCorpora/").removeprefix("corpora/")
        return (
            f"projects/{self.PROJECT_ID}/locations/{self.rag_location}"
            f"/ragCorpora/{corpus}"
        )


settings = Settings()
