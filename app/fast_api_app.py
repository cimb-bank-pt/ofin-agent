"""HTTP entry point for aix-agent-financial-advisor (A2A v1 REST).

Run locally:  uvicorn app.fast_api_app:app --port 8080 --reload
"""

import logging
import os
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.agent import ToolCall, root_agent
from app.config import settings
from app.telemetry import setup_tracing

logging.basicConfig(level=settings.LOG_LEVEL)
logger = logging.getLogger(settings.APP_NAME)

app = FastAPI(
    title="Athena Financial Advisor Agent (Ofin)",
    version="1.1.0",
    docs_url="/docs",
    openapi_url="/openapi.json",
)
setup_tracing(app)

# Vertex AI session ids must match this pattern, so the API enforces it too.
SESSION_ID_PATTERN = r"^[A-Za-z0-9_-]{1,128}$"


class A2AChatRequest(BaseModel):
    session_id: str = Field(pattern=SESSION_ID_PATTERN)
    user_id: str = Field(default="guest-customer", pattern=SESSION_ID_PATTERN)
    message: str = Field(min_length=1, max_length=8000)
    context_override: dict | None = None


class A2AChatResponse(BaseModel):
    session_id: str
    response: str
    status: Literal["success", "error"] = "success"
    intent: str | None = None
    tool_calls: list[ToolCall] = Field(default_factory=list)


@app.get("/healthz")
@app.get("/health")
async def health_check():
    """Liveness probe and revision check.

    `revision` is the Cloud Run revision (K_REVISION). The Control Tower eval
    runner reads it to make sure it tests the revision that was deployed.
    Cloud Run reserves paths that end in "z" at the Google front end, so
    external callers get 404 on /healthz. Use /health from outside.
    """
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "revision": os.environ.get("K_REVISION"),
    }


@app.post("/v1/chat", response_model=A2AChatResponse)
async def chat_endpoint(request: A2AChatRequest):
    """A2A v1 conversational route."""
    try:
        reply = await root_agent.handle_message(
            session_id=request.session_id,
            message=request.message,
            user_id=request.user_id,
            context_override=request.context_override,
        )
    except Exception:
        logger.exception("chat failed for session %s", request.session_id)
        body = A2AChatResponse(
            session_id=request.session_id,
            response="The advisor is not available now. Please try again.",
            status="error",
        )
        return JSONResponse(status_code=502, content=body.model_dump())

    if not reply.text:
        body = A2AChatResponse(
            session_id=request.session_id,
            response="The advisor returned no answer. Please try again.",
            status="error",
            intent=reply.intent,
            tool_calls=reply.tool_calls,
        )
        return JSONResponse(status_code=502, content=body.model_dump())

    return A2AChatResponse(
        session_id=reply.session_id,
        response=reply.text,
        intent=reply.intent,
        tool_calls=reply.tool_calls,
    )
