"""FastAPI backend using the shared SQLite repository."""
import logging
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, UploadFile, File
from pydantic import BaseModel, StringConstraints, ConfigDict
from sqlalchemy.exc import SQLAlchemyError
from starlette.responses import JSONResponse

import automatic_research as automatic
from academic_api import router as academic_router
import report_retrieval
import sqlite_repository as repo
import artifact_storage as artifacts
from database import projects_table
from models import ResearchProject
import llm_service
import research_service as research
from report_service import make_report
from pdf_processor import MAX_FILE_SIZE

logger = logging.getLogger(__name__)
app = FastAPI(title="AI Research Assistant",
              description="Backend API for the AI Research Assistant",
              version="1.0.0", lifespan=automatic.lifespan)

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]


class ProjectCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Title
    topic: Title
    description: Description
    research: automatic.ResearchOptions | None = None
    auto_start: bool = False


class ProjectUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Title | None = None
    topic: Title | None = None
    description: Description | None = None
    status: Literal["Active", "Completed", "Archived"] | None = None


@app.exception_handler(repo.ProjectNotFound)
async def missing_project(_request, error):
    return JSONResponse(status_code=404, content={"detail": str(error)})


@app.exception_handler(repo.DocumentConflict)
async def conflict(_request, error):
    return JSONResponse(status_code=409, content={"detail": str(error)})


@app.exception_handler(artifacts.ObjectStorageError)
async def object_storage_error(_request, error):
    return JSONResponse(status_code=503, content={"detail": str(error)})


def storage_error(message, error):
    logger.error("%s (%s)", message, type(error).__name__)
    return HTTPException(status_code=500, detail=message)


def document_metadata(document):
    return {key: value for key, value in document.items()
            if key not in ("pages", "stored_path", "file_hash")}


@app.get("/", tags=["System"])
def root():
    return {"application": "AI Research Assistant", "version": "1.0.0",
            "message": "Welcome to the AI Research Assistant API", "status": "running"}


@app.get("/health", tags=["System"])
def health_check():
    return {"status": "healthy", "service": "AI Research Assistant"}


@app.get("/api/v1/projects", tags=["Research Projects"])
def get_projects():
    try:
        projects = repo.load_projects()
    except (OSError, SQLAlchemyError) as error:
        raise storage_error("Could not load research projects.", error) from error
    return {"total": len(projects), "projects": projects}


@app.get("/api/v1/projects/{project_id}", tags=["Research Projects"])
def get_project(project_id: str):
    try:
        return repo.get_project(project_id)
    except (OSError, SQLAlchemyError) as error:
        raise storage_error("Could not load research projects.", error) from error


@app.post("/api/v1/projects", status_code=201, tags=["Research Projects"])
def create_project(data: ProjectCreate):
    try:
        if not data.auto_start and data.research is None:
            return repo.create_project(data.title, data.topic, data.description)
        project = ResearchProject(title=data.title, topic=data.topic, description=data.description).to_dict()
        with repo.connection(write=True) as conn:
            conn.execute(projects_table.insert().values(**project))
            options = data.research or automatic.ResearchOptions()
            automatic.configure(conn, project["id"], options)
            if data.auto_start:
                job = automatic.enqueue(conn, project, options)
                project["research_job"] = job
        return project
    except (OSError, SQLAlchemyError) as error:
        raise storage_error("Could not save research projects.", error) from error


@app.patch("/api/v1/projects/{project_id}", tags=["Research Projects"])
def update_project(project_id: str, data: ProjectUpdate):
    changes = data.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(422, "Provide at least one field to update.")
    if any(value is None for value in changes.values()):
        raise HTTPException(422, "Project fields cannot be null.")
    try:
        return repo.update_project(project_id, changes)
    except (OSError, SQLAlchemyError) as error:
        raise storage_error("Could not save research projects.", error) from error


@app.delete("/api/v1/projects/{project_id}", tags=["Research Projects"])
def delete_project(project_id: str):
    try:
        repo.delete_project(project_id)
    except (OSError, SQLAlchemyError) as error:
        raise storage_error("Could not delete research project.", error) from error
    return {"message": "Research project deleted successfully.", "project_id": project_id}


@app.post("/api/v1/projects/{project_id}/documents", status_code=201, tags=["Research Documents"])
def upload_pdf(project_id: str, file: UploadFile = File(...)):
    file_name = Path((file.filename or "").replace("\\", "/")).name
    if (not file_name or Path(file_name).suffix.lower() != ".pdf"
            or re.search(r'[<>:"/\\|?*\x00-\x1f]', file_name)
            or file_name.split(".")[0].upper() in {"CON", "PRN", "AUX", "NUL", *[f"COM{i}" for i in range(1, 10)], *[f"LPT{i}" for i in range(1, 10)]}):
        raise HTTPException(400, "Please upload a valid PDF file.")
    try:
        repo.get_project(project_id)
        with TemporaryDirectory() as folder:
            path = Path(folder) / file_name
            total = 0
            with path.open("wb") as output:
                while block := file.file.read(1024 * 1024):
                    total += len(block)
                    if total > MAX_FILE_SIZE:
                        raise HTTPException(413, "PDF exceeds the 50 MB limit.")
                    output.write(block)
            return document_metadata(repo.upload_document(project_id, path))
    except (repo.ProjectNotFound, repo.DocumentConflict):
        raise
    except ValueError as error:
        raise HTTPException(400, "Invalid or unreadable PDF document.") from error
    except (OSError, SQLAlchemyError) as error:
        raise storage_error("Could not save document.", error) from error


@app.get("/api/v1/projects/{project_id}/documents", tags=["Research Documents"])
def get_documents(project_id: str):
    try:
        documents = repo.get_project_documents(project_id)
    except (OSError, SQLAlchemyError) as error:
        raise storage_error("Could not load documents.", error) from error
    return {"project_id": project_id, "total": len(documents),
            "documents": [document_metadata(doc) for doc in documents]}


# Day 12 — LLM integration
@app.get("/api/v1/projects/{project_id}/documents/{document_id}/download", tags=["Documents"])
def download_document(project_id: str, document_id: str):
    from urllib.parse import quote

    content, name = repo.get_document_file(project_id, document_id)
    if isinstance(content, Path):
        return FileResponse(content, media_type="application/pdf", filename=name)
    disposition = "attachment; filename*=UTF-8''" + quote(name, safe='')
    return Response(content, media_type="application/pdf", headers={"Content-Disposition": disposition})


class SummaryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    style: Literal["brief", "detailed"] = "detailed"


@app.get("/api/v1/ai/status", tags=["Artificial Intelligence"])
def ai_status():
    return llm_service.ai_status()


@app.post("/api/v1/projects/{project_id}/documents/{document_id}/summary",
          tags=["Artificial Intelligence"])
def summarize_pdf(project_id: str, document_id: str, data: SummaryRequest):
    try:
        documents = repo.get_project_documents(project_id)
    except (OSError, SQLAlchemyError) as error:
        raise storage_error("Could not load documents.", error) from error
    document = next((doc for doc in documents if doc["id"] == document_id), None)
    if document is None:
        raise HTTPException(404, "Research document not found.")
    try:
        result = llm_service.summarize_document(document, data.style)
        record = research.save_history(project_id, "summary", document["file_name"], result)
        return {**result, "history_id": record["id"]}
    except llm_service.AIServiceError as error:
        raise HTTPException(error.status_code, str(error)) from error


from fastapi.responses import Response, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi import Request
import os
import secrets
import base64
from urllib.parse import urlparse

class QuestionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    mode: Literal["semantic", "keyword"] = "semantic"

class ResearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    mode: Literal["academic", "web", "both"] = "academic"
    agent: bool = False

@app.exception_handler(llm_service.AIServiceError)
async def ai_error(_request, error):
    return JSONResponse(status_code=error.status_code, content={"detail": str(error)})

@app.exception_handler(SQLAlchemyError)
async def sql_error(_request, error):
    logger.error("Database operation failed (%s)", type(error).__name__)
    return JSONResponse(status_code=500, content={"detail": "Database operation failed."})

@app.post("/api/v1/projects/{project_id}/index", tags=["Research AI"])
def index_project(project_id: str):
    chunks, _, model, new = research.vector_index(project_id)
    return {"total_chunks": len(chunks), "new_embeddings": new, "model": model}

@app.post("/api/v1/projects/{project_id}/ask", tags=["Research AI"])
def ask(project_id: str, data: QuestionRequest):
    return research.answer_question(project_id, data.question, data.mode)

@app.post("/api/v1/projects/{project_id}/research", tags=["Research AI"])
def research_project(project_id: str, data: ResearchRequest):
    return research.run_research(project_id, data.question, data.mode, data.agent)

@app.get("/api/v1/projects/{project_id}/history", tags=["Research History"])
def research_history(project_id: str):
    return {"history": research.history(project_id)}

@app.get("/api/v1/projects/{project_id}/report", tags=["Research Reports"])
def export_report(project_id: str):
    return Response(make_report(project_id), media_type="application/pdf", headers={"Content-Disposition": 'attachment; filename="research-report.pdf"'})

# Optional single-user password protection. Use TLS and a trusted private host in deployment.
@app.middleware("http")
async def access_control(request: Request, call_next):
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent / ".env", override=False)
    password = os.getenv("APP_PASSWORD", "")
    username = os.getenv("APP_USERNAME", "researcher")
    if request.method == "GET" and request.url.path == "/health":
        return await call_next(request)
    if os.getenv("REQUIRE_AUTH", "0") == "1" and not password:
        return JSONResponse(status_code=503, content={"detail": "Deployment authentication is not configured."})
    if password:
        header = request.headers.get("authorization", "")
        try:
            scheme, encoded = header.split(" ", 1)
            supplied = base64.b64decode(encoded, validate=True)
            valid = scheme.lower() == "basic" and secrets.compare_digest(supplied, (username+":"+password).encode())
        except (ValueError, TypeError):
            valid = False
        if not valid:
            return Response(status_code=401, headers={"WWW-Authenticate": 'Basic realm="Research workspace"'})
    if request.method in {"POST", "PATCH", "DELETE", "PUT"}:
        origin = request.headers.get("origin")
        if origin and urlparse(origin).netloc != request.headers.get("host"):
            return JSONResponse(status_code=403, content={"detail": "Cross-origin write rejected."})
    if request.method in {"POST", "PATCH", "PUT"}:
        content_type = request.headers.get("content-type", "")
        maximum = MAX_FILE_SIZE + 1024 * 1024 if content_type.startswith("multipart/form-data") else 64 * 1024
        length = request.headers.get("content-length")
        if length is not None:
            if not length.isascii() or not length.isdecimal() or len(length) > 12:
                return JSONResponse(status_code=400, content={"detail": "Invalid Content-Length."})
            if int(length) > maximum:
                return JSONResponse(status_code=413, content={"detail": "Request body exceeds its size limit."})
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store"
    return response

@app.get("/dashboard", include_in_schema=False)
def dashboard():
    return FileResponse(Path(__file__).resolve().parent / "web" / "index.html")

# The old standalone integration test copies only Python files; allow that layout.
app.mount("/assets", StaticFiles(directory=Path(__file__).resolve().parent / "web", check_dir=False), name="assets")

JOB_PATH = "/api/v1/projects/{project_id}/research-jobs"
JOB_TAG = ["Automatic Research"]


@app.get("/api/v1/projects/{project_id}/research-settings", tags=JOB_TAG)
def research_settings(project_id: str):
    return {"options": automatic.configuration(project_id)}


@app.post(JOB_PATH, status_code=202, tags=JOB_TAG)
def start_research_job(project_id: str, options: automatic.ResearchOptions):
    return automatic.start(project_id, options)


@app.get(JOB_PATH, tags=JOB_TAG)
def list_research_jobs(project_id: str):
    return {"jobs": automatic.list_jobs(project_id)}


@app.get(JOB_PATH + "/{job_id}", tags=JOB_TAG)
def get_research_job(project_id: str, job_id: str):
    return automatic.get_job(project_id, job_id)


@app.post(JOB_PATH + "/{job_id}/cancel", tags=JOB_TAG)
def cancel_research_job(project_id: str, job_id: str):
    automatic.cancel(project_id, job_id)
    return {"status": "cancelled"}


@app.post(JOB_PATH + "/{job_id}/retry", status_code=202, tags=JOB_TAG)
def retry_research_job(project_id: str, job_id: str):
    return automatic.retry(project_id, job_id)


@app.get(JOB_PATH + "/{job_id}/pdf", tags=JOB_TAG)
def download_research_job_pdf(project_id: str, job_id: str):
    job = automatic.get_job(project_id, job_id, include_pdf=True)
    if job["status"] != "completed":
        raise HTTPException(409, "The PDF is available after the job completes.")
    return Response(artifacts.read_report(job["pdf"]), media_type="application/pdf",
                    headers={"Content-Disposition": 'attachment; filename="ai-research-report.pdf"'})

@app.post(JOB_PATH + "/{job_id}/index", tags=JOB_TAG)
def index_research_report(project_id: str, job_id: str):
    items, _, model, new = report_retrieval.index(project_id, job_id)
    return {"total_chunks": len(items), "model": model, "new_embeddings": new}


@app.post(JOB_PATH + "/{job_id}/ask", tags=JOB_TAG)
def ask_about_research_report(project_id: str, job_id: str, data: QuestionRequest):
    return report_retrieval.answer(project_id, job_id, data.question, data.mode)


app.include_router(academic_router)
