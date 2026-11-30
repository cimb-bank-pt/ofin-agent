"""End-to-end ADK flow with a scripted fake model (no network)."""

from collections.abc import AsyncGenerator

import pytest
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types
from pydantic import Field

from app.agent import FinancialAdvisorAgent, build_ofin_agent
from app.guardrails.guardrail_plugin import RISK_DISCLAIMER
from app.guardrails.pii_masker import NIK_TOKEN

NIK = "3171234567890123"


class ScriptedLlm(BaseLlm):
    """Turn 1: call the calculator. Turn 2: answer in text."""

    model: str = "scripted"
    seen_requests: list = Field(default_factory=list)

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        self.seen_requests.append(llm_request)
        last = llm_request.contents[-1]
        if any(p.function_response for p in last.parts or []):
            text = "Proyeksi reksadana Anda: Rp 12.079.462,50 setelah 3 tahun."
            yield LlmResponse(
                content=types.Content(role="model", parts=[types.Part(text=text)])
            )
            return
        yield LlmResponse(
            content=types.Content(
                role="model",
                parts=[
                    types.Part(
                        function_call=types.FunctionCall(
                            id="call-1",
                            name="calculate_compound_interest",
                            args={"principal": 10_000_000, "annual_rate": 6.5, "years": 3},
                        )
                    )
                ],
            )
        )


@pytest.fixture
def agent_and_llm():
    llm = ScriptedLlm(seen_requests=[])
    ofin = build_ofin_agent()
    ofin.model = llm
    agent = FinancialAdvisorAgent(name="financial_advisor_test", sub_agents=[ofin])
    return agent, llm


async def test_full_turn(agent_and_llm):
    agent, llm = agent_and_llm
    reply = await agent.handle_message(
        session_id="s-1",
        message=f"Hitung proyeksi bunga reksadana saya, NIK {NIK}",
        context_override={"channel": "octo-mobile"},
    )

    # Intent routing ran and reached session state.
    assert reply.intent == "CALCULATION"
    # The tool ran and its output came back.
    assert [c.name for c in reply.tool_calls] == ["calculate_compound_interest"]
    assert reply.tool_calls[0].output["status"] == "success"
    # Output guardrail appended the risk disclaimer.
    assert reply.text.endswith(RISK_DISCLAIMER)

    # Input guardrail masked the NIK before the model saw it.
    first_user = llm.seen_requests[0].contents[0].parts[0].text
    assert NIK not in first_user and NIK_TOKEN in first_user
    # Routing hint was injected into the system instruction.
    assert "intent=CALCULATION" in llm.seen_requests[0].config.system_instruction

    # Session state holds intent and client context.
    session = await agent.runner().session_service.get_session(
        app_name=agent.runner().app_name, user_id="guest-customer", session_id="s-1"
    )
    assert session.state["intent"] == "CALCULATION"
    assert session.state["client_context"] == {"channel": "octo-mobile"}
