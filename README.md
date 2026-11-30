# aix-agent-financial-advisor (Ofin)

Athena wealth and savings advisor agent for CIMB Niaga. Google ADK agent
behind a FastAPI A2A v1 endpoint, deployed to Cloud Run. All model calls go
through the central LiteLLM gateway (`aix-infra-litellm`).

Matches `governance-cimb/kb/athena-ecosystem` (files 01, 05, 06, 07).

## Request flow

```
POST /v1/chat
  -> GuardrailPlugin.on_user_message_callback   mask NIK / card numbers
  -> FinancialAdvisorAgent (ADK BaseAgent)
       IntentOrchestrator.route_intent           writes state.intent
       -> ofin (ADK LlmAgent, model via LiteLLM proxy)
            tools: query_knowledge_base (Vertex AI RAG)
                   calculate_compound_interest
  -> GuardrailPlugin.after_model_callback        block secrets, mask PII,
                                                 add risk disclaimer
  <- A2AChatResponse {session_id, response, status, intent, tool_calls}
```

Sessions: `VertexAiSessionService` when `AGENT_ENGINE_ID` is set. Otherwise
`InMemorySessionService` (local only, lost on restart).

## Layout

| Path | Purpose |
| --- | --- |
| `app/fast_api_app.py` | FastAPI app: `/health`, `/healthz`, `POST /v1/chat` |
| `app/agent.py` | `FinancialAdvisorAgent(BaseAgent)`, `root_agent`, `handle_message` |
| `app/routing/orchestrator.py` | `IntentOrchestrator.route_intent` |
| `app/models/registry.py` | `ModelRegistry.adk_model()`: the ADK model through the LiteLLM proxy |
| `app/guardrails/` | `GuardrailPlugin` (ADK plugin) + `pii_masker` |
| `app/prompts/ofin_persona.py` | Ofin persona + routing hint |
| `app/tools/financial_tools.py` | ADK tools |
| `app/config/settings.py` | Environment settings (no secret defaults) |
| `app/telemetry.py` | Traces to Cloud Trace when `OTEL_EXPORT=gcp` (keeps the `ct.*` attributes) |
| `evals/cases.yaml` | Eval cases. The Control Tower eval runner sends them to the deployed agent |
| `deployment/terraform/frontend-api-keys` | API key for an API Gateway front end |
| `tests/` | Unit + end-to-end ADK test with a scripted model (no network) |

The Cloud Run manifests live in `AIPC/cloudrun-athena-dev/aix-agent-financial-advisor/`.

## Local run

```bash
uv sync --group dev
uv run pytest -q
uv run ruff check . && uv run bandit -q -r app -ll

cp .env.example .env      # set LITELLM_BASE_URL and LITELLM_API_KEY
uv run uvicorn app.fast_api_app:app --port 8080 --reload

curl -s localhost:8080/v1/chat -H 'content-type: application/json' \
  -d '{"session_id":"demo-1","message":"Hitung bunga 10 juta 6.5% selama 3 tahun"}'
```

`adk web .` from this folder also loads `root_agent` (without the FastAPI
layer and without the guardrail plugin).

## Build and deploy

- Container: `Dockerfile` (uv + `uv.lock`) or Cloud Native Buildpacks
  (`project.toml`, `Procfile`). See `AIPC/jenkins-ai-platform/`.
- Staging: record the commit ID in Control Tower (step 9), then push tag
  `staging-v<version>` on that commit. The build pipeline asks Control Tower,
  builds the image, uploads `evals/cases.yaml`, and opens a PR on the config
  repo. The Platform Engineer merges it; the deploy pipeline deploys, and the
  Control Tower eval runner scores the agent.
- Production: push tag `prod-v<version>` on the same commit. No new build;
  production gets the image that passed staging.
- The runtime account, its roles and the LiteLLM key come from the agent's
  Terraform (Platform Engineer), not from this folder.

## Eval cases

`evals/cases.yaml` lists the cases (input, fixed checks, optional judge
rubric). The eval runner calls `POST /v1/chat` on the deployed revision and
checks `status`, `intent`, `tool_calls`, and the `response` text. A case with
`expect.status: error` must be blocked (the Model Armor probe). Control Tower
compares the pass rate with its threshold.

## Known limits

- Vertex AI RAG Engine is not available in `asia-southeast2`. The default
  `RAG_LOCATION` is `asia-southeast1`. Check data-residency rules before you
  put customer documents there.
- `query_knowledge_base` uses `vertexai.rag`, which the SDK marks deprecated
  in favour of `agentplatform.Client().rag`.
- `/healthz` does not reach the container from outside Cloud Run (reserved
  path). Use `/health`.
