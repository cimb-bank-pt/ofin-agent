"""PII masking for Indonesian banking text.

Card numbers are matched first and must pass the Luhn check. Any remaining
16-digit run is treated as an NIK (KTP number).
"""

import re
from dataclasses import dataclass, field

# 13-19 digits, optional single space or hyphen between digits.
_CARD_CANDIDATE = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")
# NIK / KTP: exactly 16 digits, not part of a longer digit run.
_NIK = re.compile(r"(?<!\d)\d{16}(?!\d)")

CARD_TOKEN = "[REDACTED_CARD_NUMBER]"
NIK_TOKEN = "[REDACTED_NIK]"


@dataclass
class MaskResult:
    text: str
    findings: dict[str, int] = field(default_factory=dict)

    @property
    def masked(self) -> bool:
        return bool(self.findings)


def luhn_valid(digits: str) -> bool:
    total = 0
    for index, char in enumerate(reversed(digits)):
        value = int(char)
        if index % 2 == 1:
            value *= 2
            if value > 9:
                value -= 9
        total += value
    return total % 10 == 0


def mask_pii(text: str) -> MaskResult:
    findings: dict[str, int] = {}

    def _card(match: re.Match) -> str:
        digits = re.sub(r"\D", "", match.group(0))
        if 13 <= len(digits) <= 19 and luhn_valid(digits):
            findings["card_number"] = findings.get("card_number", 0) + 1
            return CARD_TOKEN
        return match.group(0)

    def _nik(match: re.Match) -> str:
        findings["nik"] = findings.get("nik", 0) + 1
        return NIK_TOKEN

    masked = _CARD_CANDIDATE.sub(_card, text)
    masked = _NIK.sub(_nik, masked)
    return MaskResult(text=masked, findings=findings)
