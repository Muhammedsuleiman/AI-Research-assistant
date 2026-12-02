"""Additional checks for the active SQLite storage path."""
from concurrent.futures import ThreadPoolExecutor
import pytest
import pymupdf
import sqlite_repository as repo
import text_processor
from database import migrate_records, read_database


@pytest.fixture
def isolated_repo(tmp_path, monkeypatch):
    path = tmp_path / "research.db"
    migrate_records([], [], path)
    monkeypatch.setattr(repo, "DB_FILE", path)
    monkeypatch.setattr(repo, "BASE_DIR", tmp_path)
    monkeypatch.setattr(repo, "UPLOAD_DIR", tmp_path / "uploads")
    monkeypatch.setattr(text_processor, "CHUNKS_DIR", tmp_path / "chunks")
    return tmp_path


def make_pdf(path):
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((72, 72), "Artificial intelligence supports research.")
        pdf.save(str(path))
    return path


def test_migrated_data_visible(tmp_path, monkeypatch):
    path = tmp_path / "migrated.db"
    project = {"id": "original-id", "title": "Original", "topic": "AI", "description": "Preserved",
               "status": "Active", "created_at": "2026-11-28T00:00:00+00:00"}
    doc = {"id": "original-doc", "project_id": project["id"], "file_name": "original.pdf",
           "file_hash": "original-hash", "stored_path": "uploads/original.pdf", "file_size": 100,
           "title": "Original", "author": "Unknown", "page_count": 1,
           "pages": [{"page_number": 1, "text": "Original text"}],
           "uploaded_at": "2026-11-28T00:00:00+00:00"}
    migrate_records([project], [doc], path)
    monkeypatch.setattr(repo, "DB_FILE", path)
    assert repo.get_project(project["id"]) == project
    assert repo.get_project_documents(project["id"]) == [doc]
    assert text_processor.process_project(project["id"])[0]["text"] == "Original text"


def test_parallel_project_writes(isolated_repo):
    def create(number):
        return repo.create_project(f"Project {number}", "AI", "Concurrent test")
    with ThreadPoolExecutor(max_workers=4) as pool:
        created = list(pool.map(create, range(8)))
    assert {p["id"] for p in repo.load_projects()} == {p["id"] for p in created}


def test_document_isolation_and_chunking(isolated_repo):
    one = repo.create_project("One", "AI", "First")
    two = repo.create_project("Two", "AI", "Second")
    pdf = make_pdf(isolated_repo / "sample.pdf")
    doc = repo.upload_document(one["id"], pdf)
    assert repo.get_project_documents(two["id"]) == []
    other = repo.upload_document(two["id"], pdf)
    assert other["id"] != doc["id"]
    chunks = text_processor.save_project_chunks(one["id"])
    assert len(chunks) == 1 and chunks[0]["document_id"] == doc["id"]
    assert chunks[0]["page_number"] == 1
    assert len(read_database(repo.DB_FILE)["documents"]) == 2


def test_missing_database_not_recreated(tmp_path, monkeypatch):
    path = tmp_path / "missing.db"
    monkeypatch.setattr(repo, "DB_FILE", path)
    with pytest.raises(FileNotFoundError):
        repo.load_projects()
    assert not path.exists()


def test_legacy_json_untouched(isolated_repo):
    old = isolated_repo / "projects.json"
    old.write_text("legacy snapshot", encoding="utf-8")
    repo.create_project("New SQL project", "AI", "No legacy writes")
    assert old.read_text(encoding="utf-8") == "legacy snapshot"
    assert len(repo.load_projects()) == 1
