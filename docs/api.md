# A2A v1 API — aix-agent-financial-advisor

## POST /v1/chat

Request (`A2AChatRequest`):

| Field | Type | Rule |
| --- | --- | --- |
| `session_id` | string | Required. `^[A-Za-z0-9_-]{1,128}$` (Vertex AI session id rule). Same id = same conversation. |
| `user_id` | string | Optional, default `guest-customer`. Same pattern. |
| `message` | string | Required, 1–8000 chars. PII is masked before the model sees it. |
| `context_override` | object | Optional. Stored in session state as `client_context`. |

Response (`A2AChatResponse`):

| Field | Type | Meaning |
| --- | --- | --- |
| `session_id` | string | Echo of the request id. |
| `response` | string | Final answer after output guardrails. |
| `status` | `success` \| `error` | `error` comes with HTTP 502. |
| `intent` | string | `CALCULATION`, `PRODUCT_KNOWLEDGE`, `WEALTH_ADVISORY`, or `GENERAL`. |
| `tool_calls` | array | `{name, args, output}` for each tool the agent ran. |

Errors: 422 for schema errors, 502 when the model gateway fails or returns
no answer. Internal error details are logged, never returned.

## GET /health, GET /healthz

`{"status": "healthy", "service": "<APP_NAME>"}`. From outside Cloud Run
use `/health`; Cloud Run reserves `/healthz` at its front end.

## Auth

Cloud Run IAM (`roles/run.invoker`) through the internal load balancer.
The service has no app-level auth of its own.
