"""Project repository for the API, console and text processor."""
import hashlib
import logging
import shutil
import uuid
from contextlib import ExitStack, contextmanager
from tempfile import TemporaryDirectory
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select, update, delete

from database import (
    DB_FILE as DEFAULT_DB_FILE, DATA_DIR, create_db_engine,
    projects_table, documents_table, read_rows, backend, postgres_engine, lock_writes,
)
import artifact_storage as artifacts
from models import ResearchProject
from pdf_processor import validate_pdf, extract_pdf

BASE_DIR = DATA_DIR
DB_FILE = DEFAULT_DB_FILE
UPLOAD_DIR = BASE_DIR / "uploads"
logger = logging.getLogger(__name__)


class ProjectNotFound(ValueError):
    pass


class DocumentConflict(ValueError):
    pass


def database_available():
    return backend() == 'postgresql' or DB_FILE.is_file()


@contextmanager
def connection(write=False):
    postgres = backend() == 'postgresql'
    if not postgres and not DB_FILE.is_file():
        raise FileNotFoundError("Run setup_project.py to initialize storage first.")
    engine = postgres_engine() if postgres else create_db_engine(DB_FILE)
    try:
        with engine.connect() as conn:
            if write:
                lock_writes(conn)
            try:
                yield conn
                if write:
                    conn.commit()
            except BaseException:
                conn.rollback()
                raise
    finally:
        if not postgres:
            engine.dispose()


def _find_project(conn, project_id):
    row = conn.execute(select(projects_table).where(
        projects_table.c.id == project_id
    )).mappings().first()
    if row is None:
        raise ProjectNotFound("Research project not found.")
    return dict(row)


def load_projects():
    with connection() as conn:
        return [dict(row) for row in conn.execute(
            select(projects_table).order_by(projects_table.c.created_at,
                                            projects_table.c.id)
        ).mappings()]


def get_project(project_id):
    with connection() as conn:
        return _find_project(conn, project_id)


def create_project(title, topic, description):
    project = ResearchProject(title=title, topic=topic, description=description)
    record = project.to_dict()
    with connection(write=True) as conn:
        conn.execute(projects_table.insert().values(**record))
    return record


def update_project(project_id, changes):
    if not changes or not set(changes) <= {"title", "topic", "description", "status"}:
        raise ValueError("Invalid project update.")
    cleaned = {}
    for key, value in changes.items():
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Project fields must be nonempty strings.")
        cleaned[key] = value.strip()
    if "status" in cleaned and cleaned["status"] not in {"Active", "Completed", "Archived"}:
        raise ValueError("Invalid project status.")
    with connection(write=True) as conn:
        _find_project(conn, project_id)
        conn.execute(update(projects_table).where(
            projects_table.c.id == project_id).values(**cleaned))
        return _find_project(conn, project_id)


def delete_project(project_id):
    with connection(write=True) as conn:
        _find_project(conn, project_id)
        exists = conn.execute(select(documents_table.c.id).where(
            documents_table.c.project_id == project_id).limit(1)).first()
        if exists is not None:
            raise DocumentConflict("Cannot delete a project containing documents.")
        conn.execute(delete(projects_table).where(projects_table.c.id == project_id))


def get_project_documents(project_id):
    with connection() as conn:
        _find_project(conn, project_id)
        return [dict(row) for row in conn.execute(select(documents_table).where(
            documents_table.c.project_id == project_id
        ).order_by(documents_table.c.uploaded_at, documents_table.c.id)).mappings()]


def load_documents():
    with connection() as conn:
        return read_rows(conn, documents_table)


def generate_file_hash(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as file:
        for block in iter(lambda: file.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def get_document_file(project_id, document_id):
    with connection() as conn:
        _find_project(conn, project_id)
        row = conn.execute(select(documents_table.c.stored_path, documents_table.c.file_name).where(
            documents_table.c.id == document_id, documents_table.c.project_id == project_id)).first()
    if row is None:
        raise ProjectNotFound("Research document not found.")
    stored_path, name = row
    prefix = f's3://{artifacts.UPLOAD_BUCKET}/'
    if stored_path.startswith(prefix):
        return artifacts.read(artifacts.UPLOAD_BUCKET, stored_path.removeprefix(prefix)), name
    base = BASE_DIR.resolve()
    path = (base / stored_path).resolve()
    if not path.is_relative_to(base) or not path.is_file():
        raise ProjectNotFound("Research document file not found.")
    return path, name


def upload_document(project_id, file_path):
    source = validate_pdf(file_path)
    document_id = str(uuid.uuid4())
    remote = artifacts.enabled()
    with ExitStack() as stack:
        if remote:
            folder = Path(stack.enter_context(TemporaryDirectory()))
        else:
            UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
            folder = UPLOAD_DIR
        destination = folder / f"{document_id}.pdf"
        created = False
        try:
            with destination.open("xb") as output:
                created = True
                with source.open("rb") as original:
                    shutil.copyfileobj(original, output, length=1024 * 1024)
            validate_pdf(destination)
            file_hash = generate_file_hash(destination)
            pdf = extract_pdf(destination)
            title = source.stem if pdf["title"] == destination.stem else pdf["title"]
            with connection(write=True) as conn:
                _find_project(conn, project_id)
                duplicate = conn.execute(select(documents_table.c.id).where(
                    documents_table.c.project_id == project_id,
                    documents_table.c.file_hash == file_hash).limit(1)).first()
                if duplicate is not None:
                    raise DocumentConflict("This document already exists in this project.")
                if remote:
                    key = f'pdf/{document_id}.pdf'
                    with destination.open('rb') as body:
                        stack.enter_context(artifacts.uploaded_object(artifacts.UPLOAD_BUCKET, key, body, 'pdf'))
                    stored_path = f's3://{artifacts.UPLOAD_BUCKET}/{key}'
                else:
                    stored_path = destination.relative_to(BASE_DIR).as_posix()
                record = {
                    "id": document_id, "project_id": project_id,
                    "file_name": source.name, "file_hash": file_hash, "stored_path": stored_path,
                    "file_size": pdf["file_size"], "title": title,
                    "author": pdf["author"], "page_count": pdf["page_count"],
                    "pages": pdf["pages"], "uploaded_at": datetime.now(timezone.utc).isoformat(),
                }
                conn.execute(documents_table.insert().values(**record))
            return record
        except BaseException:
            if created and not remote:
                try:
                    destination.unlink(missing_ok=True)
                except OSError:
                    logger.warning("Could not clean up a failed document upload.")
            raise
