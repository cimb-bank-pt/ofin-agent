"""ADK tools for the Ofin agent.

ADK reads each function signature and docstring to build the tool schema
for the model, so keep the docstrings accurate.
"""

import asyncio
import logging

from app.config import settings

logger = logging.getLogger(__name__)


async def query_knowledge_base(query: str) -> dict:
    """Search the CIMB Niaga knowledge base (product terms, mutual fund
    prospectuses, banking FAQ) and return the most relevant passages.

    Args:
        query: The customer question or search phrase.

    Returns:
        A dict with `status` and, on success, a list of `contexts`
        (each with `text` and `source`).
    """
    corpus = settings.rag_corpus_name
    if not corpus:
        return {
            "status": "not_configured",
            "message": "The knowledge base is not connected in this environment.",
        }
    try:
        contexts = await asyncio.to_thread(_retrieve, corpus, query)
    except Exception as exc:  # noqa: BLE001 - any RAG failure must not crash the agent turn
        logger.warning("RAG retrieval failed: %s", exc)
        return {"status": "error", "message": "Knowledge base lookup failed."}
    return {"status": "success", "contexts": contexts}


def _retrieve(corpus: str, query: str) -> list[dict]:
    import vertexai
    from vertexai import rag

    vertexai.init(project=settings.PROJECT_ID, location=settings.rag_location)
    response = rag.retrieval_query(
        text=query,
        rag_resources=[rag.RagResource(rag_corpus=corpus)],
        rag_retrieval_config=rag.RagRetrievalConfig(top_k=settings.RAG_TOP_K),
    )
    return [
        {"text": ctx.text, "source": ctx.source_uri}
        for ctx in response.contexts.contexts
    ]


async def calculate_compound_interest(
    principal: float,
    annual_rate: float,
    years: int,
    compounds_per_year: int = 1,
) -> dict:
    """Project the future value of a deposit or fund with compound interest.

    Args:
        principal: Starting amount in IDR, for example 10000000.
        annual_rate: Yearly rate in percent, for example 6.5 for 6.5%.
        years: Number of years, 1 to 50.
        compounds_per_year: Compounding periods per year (1 = yearly,
            12 = monthly).

    Returns:
        A dict with the inputs, `future_value`, and `total_interest_earned`.
    """
    if principal <= 0 or years < 1 or years > 50 or compounds_per_year < 1:
        return {
            "status": "error",
            "message": "principal must be > 0, years 1-50, compounds_per_year >= 1",
        }
    if annual_rate < 0 or annual_rate > 100:
        return {"status": "error", "message": "annual_rate must be 0-100 (percent)"}

    rate = annual_rate / 100.0
    n = compounds_per_year
    future_value = principal * (1 + rate / n) ** (n * years)
    return {
        "status": "success",
        "principal": principal,
        "annual_rate": annual_rate,
        "years": years,
        "compounds_per_year": n,
        "future_value": round(future_value, 2),
        "total_interest_earned": round(future_value - principal, 2),
        "note": "Projection only. Actual returns are not guaranteed.",
    }
