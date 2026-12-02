"""LLM/API tests: fake the provider and isolate repository data."""
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
import httpx

from api import app
import llm_service as llm
import sqlite_repository as repo

client = TestClient(app)
URL = "/api/v1/projects/p1/documents/d1/summary"


@pytest.fixture
def document():
    return {"id": "d1", "project_id": "p1", "file_name": "research.pdf",
            "pages": [{"page_number": 1, "text": "The study measured research outcomes."},
                      {"page_number": 2, "text": " "}]}


@pytest.fixture(autouse=True)
def isolated(monkeypatch, document):
    import research_service
    monkeypatch.setenv("AI_PROVIDER", "openai")
    monkeypatch.setattr(research_service, "save_history", lambda *args: {"id": "mock-history"})
    def get_docs(project_id):
        if project_id == "p1":
            return [document]
        if project_id == "p2":
            return []
        raise repo.ProjectNotFound("Research project not found.")
    monkeypatch.setattr(repo, "get_project_documents", get_docs)
    monkeypatch.setattr(llm, "settings", lambda: ("test-key", "test-model"))
    post = MagicMock(return_value=httpx.Response(200, json={
        "status": "completed", "output": [{"type": "message", "role": "assistant",
            "content": [{"type": "output_text", "text": "The study measured research outcomes [p. 1]."}]}]}))
    monkeypatch.setattr(llm.httpx, "post", post)
    return post


def test_status_hides_key():
    response = client.get("/api/v1/ai/status")
    assert response.json() == {"provider": "openai", "model": "test-model", "configured": True}
    assert "test-key" not in response.text


def test_summary_success(isolated):
    response = client.post(URL, json={"style": "brief"})
    assert response.status_code == 200
    data = response.json()
    assert data["document_id"] == "d1" and data["project_id"] == "p1"
    assert data["source_pages"] == [1] and data["style"] == "brief"
    assert "[p. 1]" in data["summary"]
    kwargs = isolated.call_args.kwargs["json"]
    assert "research outcomes" in kwargs["input"]
    assert "untrusted" in kwargs["instructions"]
    assert kwargs["store"] is False
    assert kwargs["max_output_tokens"] == 1800
    isolated.assert_called_once()
    assert isolated.call_args.kwargs["headers"]["Authorization"] == "Bearer test-key"


def test_missing_key(monkeypatch, isolated):
    monkeypatch.setattr(llm, "settings", lambda: ("", "test-model"))
    assert client.get("/api/v1/ai/status").json()["configured"] is False
    assert client.post(URL, json={}).status_code == 503
    isolated.assert_not_called()


def test_wrong_project(isolated):
    assert client.post(URL.replace("/p1/", "/p2/"), json={}).status_code == 404
    isolated.assert_not_called()


def test_unknown_project(isolated):
    assert client.post(URL.replace("/p1/", "/missing/"), json={}).status_code == 404
    isolated.assert_not_called()


def test_invalid_style(isolated):
    assert client.post(URL, json={"style": "unknown"}).status_code == 422
    isolated.assert_not_called()


def test_input_limit(document, isolated):
    document["pages"][0]["text"] = "x" * llm.MAX_SOURCE_CHARS
    assert client.post(URL, json={}).status_code == 413
    isolated.assert_not_called()


def test_empty_document(document, isolated):
    document["pages"][0]["text"] = " "
    assert client.post(URL, json={}).status_code == 422
    isolated.assert_not_called()


def test_timeout(isolated):
    isolated.side_effect = httpx.ReadTimeout("timeout")
    assert client.post(URL, json={}).status_code == 504


def test_rate_limit(isolated):
    isolated.return_value = httpx.Response(429, json={"error": "quota"})
    assert client.post(URL, json={}).status_code == 429


def test_incomplete_response(isolated):
    isolated.return_value = httpx.Response(200, json={"status": "incomplete", "output": []})
    assert client.post(URL, json={}).status_code == 502
