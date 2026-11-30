"""Intent routing for the Ofin agent.

`IntentOrchestrator.route_intent` classifies a customer message with
English and Indonesian keywords. The result goes into session state
(`intent`) and the Ofin instruction reads it as a routing hint. The LLM
still decides which tool to call.
"""

from enum import StrEnum

from pydantic import BaseModel, Field


class Intent(StrEnum):
    CALCULATION = "CALCULATION"
    PRODUCT_KNOWLEDGE = "PRODUCT_KNOWLEDGE"
    WEALTH_ADVISORY = "WEALTH_ADVISORY"
    GENERAL = "GENERAL"


class IntentClassificationResult(BaseModel):
    intent: Intent
    confidence: float = Field(ge=0.0, le=1.0)
    suggested_tools: list[str] = Field(default_factory=list)
    matched_keywords: list[str] = Field(default_factory=list)


_RULES: list[tuple[Intent, list[str], list[str]]] = [
    (
        Intent.CALCULATION,
        [
            "calculate", "compound", "interest", "projection", "simulate",
            "hitung", "bunga", "proyeksi", "simulasi", "imbal hasil",
        ],
        ["calculate_compound_interest"],
    ),
    (
        Intent.PRODUCT_KNOWLEDGE,
        [
            "product", "prospectus", "faq", "terms", "fee", "brochure",
            "produk", "prospektus", "syarat", "biaya", "brosur", "tabungan",
            "deposito",
        ],
        ["query_knowledge_base"],
    ),
    (
        Intent.WEALTH_ADVISORY,
        [
            "invest", "portfolio", "mutual fund", "fund", "bond", "stock",
            "risk profile", "retire", "investasi", "portofolio", "reksadana",
            "reksa dana", "obligasi", "saham", "profil risiko", "pensiun",
        ],
        ["query_knowledge_base", "calculate_compound_interest"],
    ),
]


class IntentOrchestrator:
    """Routing and intent classifier for tool selection."""

    async def route_intent(self, text: str) -> IntentClassificationResult:
        return self.classify(text)

    @staticmethod
    def classify(text: str) -> IntentClassificationResult:
        lowered = text.lower()
        best: IntentClassificationResult | None = None
        for intent, keywords, tools in _RULES:
            hits = [word for word in keywords if word in lowered]
            if not hits:
                continue
            confidence = min(0.5 + 0.15 * len(hits), 0.95)
            if best is None or len(hits) > len(best.matched_keywords):
                best = IntentClassificationResult(
                    intent=intent,
                    confidence=confidence,
                    suggested_tools=tools,
                    matched_keywords=hits,
                )
        return best or IntentClassificationResult(
            intent=Intent.GENERAL, confidence=0.3
        )
