"""Run the original checks plus SQLite-backed integration and API tests."""
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import pymupdf
from database import migrate_records

BASE_DIR = Path(__file__).resolve().parent
# Never use deployment credentials or live storage during automated tests.
os.environ["APP_PASSWORD"] = ""
os.environ["REQUIRE_AUTH"] = "0"
os.environ["RESEARCH_DB_BACKEND"] = "sqlite"
os.environ["RESEARCH_STORAGE_BACKEND"] = "local"
os.environ.pop("RESEARCH_DATA_DIR", None)
TEST_FILES = ["test_models.py", "test_pdf_processor.py", "test_document_manager.py", "test_text_processor.py"]
APPLICATION_FILES = ["main.py", "models.py", "storage.py", "pdf_processor.py", "document_manager.py",
                     "text_processor.py", "database.py", "sqlite_repository.py", "api.py", "llm_service.py", "research_service.py", "report_service.py", "automatic_research.py", "report_retrieval.py", "academic_api.py", "academic_models.py", "academic_research.py",
                     "academic_export.py", "academic_quality.py", "academic_retrieval.py", "academic_inputs.py", "artifact_storage.py"]


def run_module_tests():
    for name in TEST_FILES:
        print(f"\nRUNNING: {name}", flush=True)
        subprocess.run([sys.executable, str(BASE_DIR / name)], cwd=BASE_DIR, check=True, timeout=300)


def run_application(folder, user_inputs):
    result = subprocess.run([sys.executable, str(folder / "main.py")],
                            input="\n".join(user_inputs) + "\n", text=True, encoding="utf-8",
                            capture_output=True, cwd=folder,
                            env={**os.environ, "PYTHONIOENCODING": "utf-8"}, timeout=300)
    if result.returncode != 0:
        raise RuntimeError(result.stdout + "\n" + result.stderr)
    return result.stdout


def test_end_to_end():
    with TemporaryDirectory() as folder_name:
        folder = Path(folder_name)
        for name in APPLICATION_FILES:
            shutil.copy2(BASE_DIR / name, folder / name)
        migrate_records([], [], folder / "research.db")
        pdf_path = folder / "research.pdf"
        with pymupdf.open() as pdf:
            pdf.new_page().insert_text((72, 72), "Artificial intelligence supports research.")
            pdf.save(str(pdf_path))
        output = run_application(folder, ["1", "AI Research", "Machine Learning", "Integration test",
                                          "3", "1", "1", str(pdf_path), "2", "1", "3", "1", "4", "6"])
        assert "Research project created successfully!" in output, output
        assert "Document uploaded successfully!" in output, output
        assert "Documents processed successfully!" in output, output
        print("Project creation, upload and processing - PASSED")
        conn = sqlite3.connect(folder / "research.db")
        try:
            project_id, = conn.execute("SELECT id FROM projects").fetchone()
            stored_path, pages = conn.execute("SELECT stored_path, pages FROM documents WHERE project_id=?",
                                              (project_id,)).fetchone()
        finally:
            conn.close()
        assert (folder / stored_path).is_file()
        assert pdf_path.is_file()
        assert "Artificial intelligence" in json.loads(pages)[0]["text"]
        data = json.loads((folder / "chunks" / f"{project_id}.json").read_text(encoding="utf-8"))
        assert data["total_chunks"] == 1
        assert data["chunks"][0]["page_number"] == 1
        assert not (folder / "projects.json").exists()
        assert not (folder / "documents.json").exists()
        print("SQLite persistence and page references - PASSED")
        output = run_application(folder, ["2", "3", "2", "1", "4", "6"])
        assert "AI Research" in output, output
        assert "Total research projects: 1" in output, output
        assert "Total documents: 1" in output, output
        assert "research.pdf" in output, output
        print("Application restart and data recovery - PASSED")
        # Independently verify that the API sees the exact same records as the CLI.
        result = subprocess.run([sys.executable, "-c", "from fastapi.testclient import TestClient; "
            "from api import app; import sys; c=TestClient(app); "
            "p=c.get('/api/v1/projects'); assert p.status_code==200; "
            "assert p.json()['projects'][0]['id']==sys.argv[1]; "
            "d=c.get('/api/v1/projects/'+sys.argv[1]+'/documents'); "
            "assert d.status_code==200 and d.json()['total']==1", project_id],
            cwd=folder, capture_output=True, text=True, timeout=300)
        assert result.returncode == 0, result.stdout + result.stderr
        print("API and console share SQLite storage - PASSED")
    print("End-to-end integration test passed!")


def main():
    print("AI RESEARCH ASSISTANT - TEST SUITE", flush=True)
    run_module_tests()
    test_end_to_end()
    subprocess.run([sys.executable, "-m", "pytest", "test_api.py", "test_database.py",
                    "test_sqlite_repository.py", "test_llm.py", "test_research.py", "test_gemini.py", "test_automatic_research.py", "test_academic_research.py", "test_neon_storage.py", "-v"], cwd=BASE_DIR, check=True, timeout=600)
    print("\nALL TEST SUITES PASSED!")


if __name__ == "__main__":
    main()
