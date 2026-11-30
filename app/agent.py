"""Ofin financial advisor agent (Google ADK).

Structure:
    FinancialAdvisorAgent (custom ADK BaseAgent, root)
      1. IntentOrchestrator.route_intent -> writes `intent` to session state
      2. delegates to `ofin` (LlmAgent) with the two financial tools
    GuardrailPlugin (ADK plugin) masks PII on input and checks output.
    Model calls go through aix-infra-litellm (ModelRegistry.adk_model).
    Sessions: VertexAiSessionService when AGENT_ENGINE_ID is set,
    otherwise InMemorySessionService (local dev only).
"""

from collections.abc import AsyncGenerator

from google.adk.agents import BaseAgent, LlmAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.apps import App
from google.adk.events import Event, EventActions
from google.adk.runners import Runner
from google.adk.sessions import (
    BaseSessionService,
    InMemorySessionService,
    VertexAiSessionService,
)
from google.genai import types
from pydantic import BaseModel, Field, PrivateAttr

from app.config import settings
from app.guardrails.guardrail_plugin import GuardrailPlugin
from app.models.registry import model_registry
from app.prompts.ofin_persona import INSTRUCTION
from app.routing.orchestrator import IntentOrchestrator
from app.tools.financial_tools import (
    calculate_compound_interest,
    query_knowledge_base,
)


class ToolCall(BaseModel):
    name: str
    args: dict = Field(default_factory=dict)
    output: dict | None = None


class AgentReply(BaseModel):
    session_id: str
    text: str
    intent: str | None = None
    tool_calls: list[ToolCall] = Field(default_factory=list)


def build_session_service() -> BaseSessionService:
    if settings.AGENT_ENGINE_ID:
        return VertexAiSessionService(
            project=settings.PROJECT_ID,
            location=settings.LOCATION,
            agent_engine_id=settings.AGENT_ENGINE_ID,
        )
    return InMemorySessionService()


def build_ofin_agent() -> LlmAgent:
    return LlmAgent(
        name="ofin",
        description="CIMB Niaga wealth and savings advisor persona.",
        model=model_registry.adk_model(settings.DEFAULT_MODEL),
        instruction=INSTRUCTION,
        tools=[query_knowledge_base, calculate_compound_interest],
        generate_content_config=types.GenerateContentConfig(temperature=0.2),
    )


class FinancialAdvisorAgent(BaseAgent):
    """Root agent: classify intent, then hand the turn to Ofin."""

    orchestrator: IntentOrchestrator = Field(default_factory=IntentOrchestrator)
    _runner: Runner | None = PrivateAttr(default=None)

    async def _run_async_impl(
        self, ctx: InvocationContext
    ) -> AsyncGenerator[Event, None]:
        text = _content_text(ctx.user_content)
        result = await self.orchestrator.route_intent(text)
        yield Event(
            invocation_id=ctx.invocation_id,
            author=self.name,
            branch=ctx.branch,
            actions=EventActions(
                state_delta={
                    "intent": result.intent.value,
                    "suggested_tools": ", ".join(result.suggested_tools) or "none",
                }
            ),
        )
        async for event in self.sub_agents[0].run_async(ctx):
            yield event

    # ----- service entry point -------------------------------------------

    def runner(self) -> Runner:
        if self._runner is None:
            self._runner = Runner(
                app=App(
                    name=settings.APP_NAME.replace("-", "_"),
                    root_agent=self,
                    plugins=[GuardrailPlugin()],
                ),
                session_service=build_session_service(),
                auto_create_session=True,
            )
        return self._runner

    async def handle_message(
        self,
        session_id: str,
        message: str,
        user_id: str = "guest-customer",
        context_override: dict | None = None,
    ) -> AgentReply:
        content = types.Content(role="user", parts=[types.Part(text=message)])
        reply = AgentReply(session_id=session_id, text="")
        calls_by_id: dict[str, ToolCall] = {}
        # Client metadata goes under one key so callers cannot overwrite
        # agent-owned state such as `intent`.
        state_delta = {"client_context": context_override} if context_override else None

        async for event in self.runner().run_async(
            user_id=user_id,
            session_id=session_id,
            new_message=content,
            state_delta=state_delta,
        ):
            delta = event.actions.state_delta if event.actions else None
            if delta and "intent" in delta:
                reply.intent = delta["intent"]
            for call in event.get_function_calls():
                tool_call = ToolCall(name=call.name, args=dict(call.args or {}))
                calls_by_id[call.id or call.name] = tool_call
                reply.tool_calls.append(tool_call)
            for response in event.get_function_responses():
                target = calls_by_id.get(response.id or response.name)
                if target is not None:
                    target.output = response.response
            if event.is_final_response():
                text = _content_text(event.content)
                if text:
                    reply.text = text
        return reply


def _content_text(content: types.Content | None) -> str:
    if not content or not content.parts:
        return ""
    return "".join(p.text for p in content.parts if p.text and not p.thought)


root_agent = FinancialAdvisorAgent(
    name="financial_advisor",
    description="Athena financial advisor: intent routing + Ofin persona.",
    sub_agents=[build_ofin_agent()],
)
