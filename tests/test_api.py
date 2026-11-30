from fastapi.testclient import TestClient

from app import fast_api_app
from app.agent import AgentReply, FinancialAdvisorAgent, ToolCall

client = TestClient(fast_api_app.app)


def test_health_paths():
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/healthz").status_code == 200


def test_health_reports_revision(monkeypatch):
    monkeypatch.setenv("K_REVISION", "aix-agent-financial-advisor-r1a2b3c4d")
    assert client.get("/health").json()["revision"] == "aix-agent-financial-advisor-r1a2b3c4d"


def test_chat_success(monkeypatch):
    async def fake_handle(self, **kwargs):
        return AgentReply(
            session_id=kwargs["session_id"],
            text="ok",
            intent="GENERAL",
            tool_calls=[ToolCall(name="t", args={}, output={"status": "success"})],
        )

    monkeypatch.setattr(FinancialAdvisorAgent, "handle_message", fake_handle)
    body = client.post("/v1/chat", json={"session_id": "abc", "message": "halo"}).json()
    assert body["status"] == "success"
    assert body["response"] == "ok"
    assert body["tool_calls"][0]["name"] == "t"


def test_chat_rejects_bad_session_id():
    response = client.post("/v1/chat", json={"session_id": "../x", "message": "hi"})
    assert response.status_code == 422


def test_chat_error_hides_details(monkeypatch):
    async def boom(self, **kwargs):
        raise RuntimeError("secret internal detail")

    monkeypatch.setattr(FinancialAdvisorAgent, "handle_message", boom)
    response = client.post("/v1/chat", json={"session_id": "abc", "message": "hi"})
    assert response.status_code == 502
    assert "secret" not in response.text
    assert response.json()["status"] == "error"
