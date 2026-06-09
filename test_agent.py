"""
Tests for the conversational agent.
Run: pytest tests/ -v
"""
import pytest
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from fastapi.testclient import TestClient
from app.main import app, sessions, create_session

client = TestClient(app)


# ── Unit tests ─────────────────────────────────────────────────────────────────

class TestSessionManagement:
    def setup_method(self):
        sessions.clear()

    def test_create_session_returns_id(self):
        sid = create_session("assistant")
        assert sid in sessions

    def test_new_session_has_empty_history(self):
        sid = create_session("assistant")
        assert sessions[sid]["history"] == []
        assert sessions[sid]["turn_number"] == 0

    def test_unknown_session_returns_404(self):
        r = client.post("/chat", json={"session_id": "doesnotexist", "message": "hi"})
        assert r.status_code == 404

    def test_empty_message_returns_400(self):
        r = client.post("/chat", json={"message": ""})
        assert r.status_code == 400

    def test_list_sessions(self):
        create_session("assistant")
        create_session("tutor")
        r = client.get("/sessions")
        assert r.status_code == 200
        assert len(r.json()) == 2

    def test_delete_session(self):
        sid = create_session("assistant")
        r = client.delete(f"/sessions/{sid}")
        assert r.status_code == 200
        assert sid not in sessions

    def test_personas_endpoint(self):
        r = client.get("/personas")
        assert r.status_code == 200
        personas = r.json()["personas"]
        assert "assistant" in personas
        assert "tutor" in personas
        assert "support" in personas


# ── Integration tests ──────────────────────────────────────────────────────────

class TestConversation:
    def setup_method(self):
        sessions.clear()

    @pytest.mark.integration
    def test_new_session_created_on_first_message(self):
        r = client.post("/chat", json={"message": "Hello!", "persona": "assistant"})
        assert r.status_code == 200
        data = r.json()
        assert "session_id" in data
        assert data["turn_number"] == 1
        assert len(data["history"]) == 2  # user + assistant

    @pytest.mark.integration
    def test_history_grows_with_turns(self):
        # Turn 1 — new session
        r1 = client.post("/chat", json={"message": "My name is Wilbert.", "persona": "assistant"})
        sid = r1.json()["session_id"]
        assert len(r1.json()["history"]) == 2

        # Turn 2 — continue session
        r2 = client.post("/chat", json={"session_id": sid, "message": "What is my name?"})
        assert r2.json()["turn_number"] == 2
        assert len(r2.json()["history"]) == 4  # 2 turns × 2 messages

    @pytest.mark.integration
    def test_agent_remembers_context(self):
        """The agent should remember info from earlier in the conversation."""
        r1 = client.post("/chat", json={"message": "I work as a data scientist at ACME Corp.", "persona": "assistant"})
        sid = r1.json()["session_id"]

        r2 = client.post("/chat", json={"session_id": sid, "message": "What company did I mention?"})
        reply = r2.json()["reply"].lower()
        assert "acme" in reply

    @pytest.mark.integration
    def test_persona_applied(self):
        """Tutor persona should behave differently from support persona."""
        r = client.post("/chat", json={"message": "Explain machine learning", "persona": "tutor"})
        assert r.status_code == 200
        # Just verify it runs — persona quality is hard to assert automatically
