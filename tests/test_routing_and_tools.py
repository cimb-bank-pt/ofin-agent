from app.routing.orchestrator import Intent, IntentOrchestrator
from app.tools.financial_tools import calculate_compound_interest, query_knowledge_base


async def test_route_calculation():
    result = await IntentOrchestrator().route_intent("Tolong hitung bunga deposito saya")
    assert result.intent == Intent.CALCULATION
    assert "calculate_compound_interest" in result.suggested_tools


async def test_route_wealth_advisory():
    result = await IntentOrchestrator().route_intent(
        "Berapa proyeksi reksadana pendapatan tetap saya? Saya mau investasi"
    )
    assert result.intent in (Intent.WEALTH_ADVISORY, Intent.CALCULATION)


async def test_route_general():
    result = await IntentOrchestrator().route_intent("Halo, selamat pagi")
    assert result.intent == Intent.GENERAL
    assert result.suggested_tools == []


async def test_compound_interest_yearly():
    out = await calculate_compound_interest(10_000_000, 6.5, 3)
    assert out["status"] == "success"
    assert out["future_value"] == round(10_000_000 * 1.065**3, 2)


async def test_compound_interest_monthly():
    out = await calculate_compound_interest(1_000_000, 12, 1, compounds_per_year=12)
    assert out["future_value"] == round(1_000_000 * 1.01**12, 2)


async def test_compound_interest_rejects_bad_input():
    assert (await calculate_compound_interest(-1, 5, 1))["status"] == "error"
    assert (await calculate_compound_interest(100, 500, 1))["status"] == "error"


async def test_knowledge_base_not_configured(monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "RAG_CORPUS_ID", "")
    out = await query_knowledge_base("biaya reksadana")
    assert out["status"] == "not_configured"


def test_rag_corpus_name_forms(monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "RAG_CORPUS_ID", "123")
    assert settings.rag_corpus_name == (
        "projects/devx-cimb-ct-poc/locations/asia-southeast1/ragCorpora/123"
    )
    full = "projects/p/locations/l/ragCorpora/9"
    monkeypatch.setattr(settings, "RAG_CORPUS_ID", full)
    assert settings.rag_corpus_name == full
