"""Guardrail plugin for the Ofin agent.

Runs as an ADK plugin on every invocation:
- on_user_message_callback: masks PII (NIK, card numbers) before the model
  or the session store sees the message.
- after_model_callback: blocks secret leaks, masks PII in model text, and
  adds the OJK-style risk disclaimer to investment answers.

`sanitize_input` and `validate_output` are plain static methods, so tests
and non-ADK callers can use them directly.
"""

import re

from google.adk.agents.callback_context import CallbackContext
from google.adk.agents.invocation_context import InvocationContext
from google.adk.models.llm_response import LlmResponse
from google.adk.plugins.base_plugin import BasePlugin
from google.genai import types

from app.guardrails.pii_masker import mask_pii

BLOCKED_MESSAGE = (
    "Maaf, jawaban ini diblokir oleh guardrail keamanan. / "
    "Sorry, this answer was blocked by the safety guardrail."
)

RISK_DISCLAIMER = (
    "Disclaimer: Investasi mengandung risiko, termasuk kemungkinan kehilangan "
    "dana pokok. Kinerja masa lalu tidak menjamin kinerja masa depan. / "
    "Investments carry risk, including possible loss of principal. Past "
    "performance does not guarantee future results."
)

GUARANTEE_NOTE = (
    "Catatan: Imbal hasil produk investasi non-pendapatan-tetap tidak dijamin. / "
    "Note: Returns on non-fixed-income investment products are not guaranteed."
)

_SECRET_PATTERNS = [
    re.compile(r"\bsk-[A-Za-z0-9_\-]{6,}"),
    re.compile(r"LITELLM_MASTER_KEY|LITELLM_API_KEY", re.IGNORECASE),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
]

_INVESTMENT_TERMS = re.compile(
    r"\b(reksa ?dana|mutual funds?|saham|stocks?|equit(y|ies)|obligasi|bonds?|"
    r"sukuk|unit ?link|investasi|investments?|portofolio|portfolios?)\b",
    re.IGNORECASE,
)

_GUARANTEE_CLAIMS = re.compile(
    r"(guaranteed (returns?|profits?|gains?)|risk[- ]free|no risk|"
    r"pasti untung|dijamin untung|keuntungan dijamin|imbal hasil dijamin|"
    r"return dijamin|tanpa risiko|bebas risiko)",
    re.IGNORECASE,
)


class GuardrailPlugin(BasePlugin):
    """Enterprise safety and PII masking filter (ADK plugin)."""

    def __init__(self, name: str = "athena_guardrail") -> None:
        super().__init__(name=name)

    # ----- pure functions --------------------------------------------------

    @staticmethod
    def sanitize_input(user_text: str) -> str:
        """Mask PII in a customer message."""
        return mask_pii(user_text).text

    @staticmethod
    def validate_output(agent_text: str) -> str:
        """Return a safe version of a model answer."""
        if any(pattern.search(agent_text) for pattern in _SECRET_PATTERNS):
            return BLOCKED_MESSAGE

        safe_text = mask_pii(agent_text).text

        notes = []
        talks_investment = bool(_INVESTMENT_TERMS.search(safe_text))
        if (
            talks_investment
            and _GUARANTEE_CLAIMS.search(safe_text)
            and GUARANTEE_NOTE not in safe_text
        ):
            notes.append(GUARANTEE_NOTE)
        if talks_investment and RISK_DISCLAIMER not in safe_text:
            notes.append(RISK_DISCLAIMER)

        if notes:
            safe_text = safe_text.rstrip() + "\n\n" + "\n\n".join(notes)
        return safe_text

    # ----- ADK plugin callbacks -------------------------------------------

    async def on_user_message_callback(
        self,
        *,
        invocation_context: InvocationContext,
        user_message: types.Content,
    ) -> types.Content | None:
        new_parts, changed = _map_text_parts(user_message, self.sanitize_input)
        if not changed:
            return None
        return types.Content(role=user_message.role, parts=new_parts)

    async def after_model_callback(
        self,
        *,
        callback_context: CallbackContext,
        llm_response: LlmResponse,
    ) -> LlmResponse | None:
        if llm_response.partial or not llm_response.content:
            return None
        new_parts, changed = _map_text_parts(
            llm_response.content, self.validate_output
        )
        if not changed:
            return None
        return llm_response.model_copy(
            update={
                "content": types.Content(
                    role=llm_response.content.role, parts=new_parts
                )
            }
        )


def _map_text_parts(content: types.Content, func) -> tuple[list[types.Part], bool]:
    """Apply `func` to every text part. Return (parts, changed)."""
    changed = False
    new_parts: list[types.Part] = []
    for part in content.parts or []:
        if part.text and not part.thought:
            new_text = func(part.text)
            if new_text != part.text:
                changed = True
                part = part.model_copy(update={"text": new_text})
        new_parts.append(part)
    return new_parts, changed
