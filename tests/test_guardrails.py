from google.genai import types

from app.guardrails.guardrail_plugin import (
    BLOCKED_MESSAGE,
    GUARANTEE_NOTE,
    RISK_DISCLAIMER,
    GuardrailPlugin,
)
from app.guardrails.pii_masker import CARD_TOKEN, NIK_TOKEN, luhn_valid, mask_pii

VALID_CARD = "4111 1111 1111 1111"  # Luhn-valid test number
NIK = "3171234567890123"  # 16 digits, fails Luhn


def test_luhn():
    assert luhn_valid("4111111111111111")
    assert not luhn_valid(NIK)


def test_card_masked_before_nik():
    result = mask_pii(f"kartu saya {VALID_CARD} ya")
    assert CARD_TOKEN in result.text
    assert NIK_TOKEN not in result.text
    assert result.findings == {"card_number": 1}


def test_nik_masked():
    result = mask_pii(f"NIK saya {NIK}")
    assert result.text == f"NIK saya {NIK_TOKEN}"
    assert result.findings == {"nik": 1}


def test_short_numbers_untouched():
    text = "Telepon 081234567890, rekening 1234567890"
    assert mask_pii(text).text == text


def test_secret_leak_blocked():
    assert GuardrailPlugin.validate_output("key is sk-abcdef123456") == BLOCKED_MESSAGE


def test_investment_answer_gets_disclaimer():
    out = GuardrailPlugin.validate_output("Reksadana pendapatan tetap cocok untuk Anda.")
    assert out.endswith(RISK_DISCLAIMER)
    assert GUARANTEE_NOTE not in out


def test_guarantee_claim_gets_note():
    out = GuardrailPlugin.validate_output("This mutual fund has guaranteed returns.")
    assert GUARANTEE_NOTE in out and RISK_DISCLAIMER in out


def test_validate_output_is_idempotent():
    once = GuardrailPlugin.validate_output("Saham ini bebas risiko.")
    assert GuardrailPlugin.validate_output(once) == once


def test_non_investment_answer_unchanged():
    text = "Kantor cabang buka pukul 08.00."
    assert GuardrailPlugin.validate_output(text) == text


async def test_plugin_masks_user_message():
    plugin = GuardrailPlugin()
    message = types.Content(role="user", parts=[types.Part(text=f"NIK {NIK}")])
    new = await plugin.on_user_message_callback(
        invocation_context=None, user_message=message
    )
    assert new.parts[0].text == f"NIK {NIK_TOKEN}"


async def test_plugin_leaves_clean_message():
    plugin = GuardrailPlugin()
    message = types.Content(role="user", parts=[types.Part(text="halo")])
    assert (
        await plugin.on_user_message_callback(
            invocation_context=None, user_message=message
        )
        is None
    )
