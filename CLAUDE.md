# aix-agent-financial-advisor — notes for coding agents

- Python 3.11, uv. Install: `uv sync --group dev`. Test: `uv run pytest -q`.
  Lint: `uv run ruff check .`, `uv run bandit -q -r app -ll` (the PR pipeline runs all three).
- Run: `uv run uvicorn app.fast_api_app:app --port 8080 --reload`.
- The ADK root agent is `app.agent.root_agent` (`FinancialAdvisorAgent`).
- All model calls go through LiteLLM (`app/models/registry.py`). Do not call
  Vertex AI or provider SDKs for chat directly.
- Do not put literal curly braces in `app/prompts/ofin_persona.py`. ADK
  reads `{name}` as a session-state placeholder.
- Settings have no secret defaults. Secrets come from Secret Manager
  through the Cloud Run manifest.
- Cloud Run manifests are in `AIPC/cloudrun-athena-dev/`, not here.
- External health checks must use `/health`. Cloud Run reserves `/healthz`.
