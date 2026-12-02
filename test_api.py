"""Day 9 API regression tests, now isolated in a temporary SQLite database."""
import pytest
import pymupdf
from fastapi.testclient import TestClient
from api import app
from database import migrate_records
import sqlite_repository as repo

client = TestClient(app)
PROJECTS_URL = "/api/v1/projects"


@pytest.fixture(autouse=True)
def isolated_storage(tmp_path, monkeypatch):
    path = tmp_path / "research.db"
    migrate_records([], [], path)
    monkeypatch.setattr(repo, "DB_FILE", path)
    monkeypatch.setattr(repo, "BASE_DIR", tmp_path)
    monkeypatch.setattr(repo, "UPLOAD_DIR", tmp_path / "uploads")


@pytest.fixture
def sample_project():
    return repo.create_project("Artificial Intelligence", "Machine Learning", "Test research project")


@pytest.fixture
def sample_pdf():
    with pymupdf.open() as document:
        page = document.new_page()
        page.insert_text((72, 72), "Artificial intelligence supports research.")
        return document.tobytes()


def upload_sample(project_id, pdf_content):
    return client.post(f"{PROJECTS_URL}/{project_id}/documents",
                       files={"file": ("research.pdf", pdf_content, "application/pdf")})


def test_root():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["status"] == "running"


def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_empty_projects():
    response = client.get(PROJECTS_URL)
    assert response.status_code == 200
    assert response.json() == {"total": 0, "projects": []}


def test_get_projects(sample_project):
    response = client.get(PROJECTS_URL)
    assert response.status_code == 200
    assert response.json() == {"total": 1, "projects": [sample_project]}


def test_get_project(sample_project):
    response = client.get(f"{PROJECTS_URL}/{sample_project['id']}")
    assert response.status_code == 200
    assert response.json() == sample_project


def test_project_not_found():
    response = client.get(f"{PROJECTS_URL}/invalid-id")
    assert response.status_code == 404
    assert response.json()["detail"] == "Research project not found."


def test_corrupted_storage():
    repo.DB_FILE.write_bytes(b"invalid SQLite database")
    response = client.get(PROJECTS_URL)
    assert response.status_code == 500
    assert response.json()["detail"] == "Could not load research projects."


def test_api_documentation():
    response = client.get("/openapi.json")
    assert response.status_code == 200
    assert PROJECTS_URL in response.json()["paths"]


def test_create_project():
    response = client.post(PROJECTS_URL, json={"title": "AI Research", "topic": "AI",
                                             "description": "New research project"})
    assert response.status_code == 201
    project = response.json()
    assert project["title"] == "AI Research"
    assert project["status"] == "Active"
    assert project["id"] and project["created_at"]
    assert repo.load_projects() == [project]


def test_invalid_project_data():
    response = client.post(PROJECTS_URL, json={"title": "   ", "topic": "AI",
                                             "description": "Invalid project"})
    assert response.status_code == 422
    assert repo.load_projects() == []


def test_update_project(sample_project):
    response = client.patch(f"{PROJECTS_URL}/{sample_project['id']}",
                            json={"title": "Updated Research", "status": "Completed"})
    assert response.status_code == 200
    project = response.json()
    assert project == {**sample_project, "title": "Updated Research", "status": "Completed"}
    assert repo.load_projects() == [project]


def test_invalid_update(sample_project):
    url = f"{PROJECTS_URL}/{sample_project['id']}"
    for payload in [{}, {"title": None}, {"title": "   "}, {"status": "Invalid status"},
                    {"id": "replacement-id"}]:
        assert client.patch(url, json=payload).status_code == 422
    assert repo.load_projects() == [sample_project]


def test_delete_project(sample_project):
    url = f"{PROJECTS_URL}/{sample_project['id']}"
    assert client.delete(url).status_code == 200
    assert repo.load_projects() == []
    assert client.get(url).status_code == 404


def test_delete_unknown_project():
    assert client.delete(f"{PROJECTS_URL}/invalid-id").status_code == 404


def test_upload_pdf(sample_project, sample_pdf):
    response = upload_sample(sample_project["id"], sample_pdf)
    assert response.status_code == 201
    document = response.json()
    assert document["file_name"] == "research.pdf"
    assert document["page_count"] == 1
    assert document["project_id"] == sample_project["id"]
    assert "pages" not in document and "stored_path" not in document
    saved = repo.load_documents()
    assert len(saved) == 1
    assert "Artificial intelligence" in saved[0]["pages"][0]["text"]
    assert (repo.BASE_DIR / saved[0]["stored_path"]).is_file()


def test_duplicate_pdf(sample_project, sample_pdf):
    assert upload_sample(sample_project["id"], sample_pdf).status_code == 201
    assert upload_sample(sample_project["id"], sample_pdf).status_code == 409
    assert len(repo.load_documents()) == 1
    assert len(list(repo.UPLOAD_DIR.glob("*.pdf"))) == 1


def test_invalid_pdf(sample_project):
    response = client.post(f"{PROJECTS_URL}/{sample_project['id']}/documents",
                           files={"file": ("sample.txt", b"Not a PDF", "text/plain")})
    assert response.status_code == 400
    assert upload_sample(sample_project["id"], b"Invalid PDF content").status_code == 400
    assert repo.load_documents() == []
    assert not list(repo.UPLOAD_DIR.glob("*.pdf"))


def test_get_documents(sample_project, sample_pdf):
    assert upload_sample(sample_project["id"], sample_pdf).status_code == 201
    response = client.get(f"{PROJECTS_URL}/{sample_project['id']}/documents")
    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["documents"][0]["file_name"] == "research.pdf"


def test_protect_project_documents(sample_project, sample_pdf):
    assert upload_sample(sample_project["id"], sample_pdf).status_code == 201
    assert client.delete(f"{PROJECTS_URL}/{sample_project['id']}").status_code == 409
    assert len(repo.load_projects()) == 1
    assert len(repo.load_documents()) == 1


def test_unknown_project_documents(sample_pdf):
    assert upload_sample("invalid-id", sample_pdf).status_code == 404
    assert client.get(f"{PROJECTS_URL}/invalid-id/documents").status_code == 404
    assert repo.load_documents() == []
