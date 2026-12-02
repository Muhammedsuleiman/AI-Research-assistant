"""Page-aware text cleaning and chunk generation from SQLite documents."""
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from sqlite_repository import get_project_documents
from database import DATA_DIR

BASE_DIR = DATA_DIR
CHUNKS_DIR = BASE_DIR / "chunks"
CHUNK_SIZE = 200
CHUNK_OVERLAP = 40


def clean_text(text: str) -> str:
    if not isinstance(text, str):
        raise ValueError("Text must be a string.")
    return re.sub(r"\s+", " ", text).strip()


def chunk_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list:
    if type(chunk_size) is not int or chunk_size <= 0:
        raise ValueError("Chunk size must be a positive integer.")
    if type(overlap) is not int or not 0 <= overlap < chunk_size:
        raise ValueError("Overlap must be between 0 and chunk size.")
    words = clean_text(text).split()
    chunks = []
    for start in range(0, len(words), chunk_size - overlap):
        end = min(start + chunk_size, len(words))
        chunks.append(" ".join(words[start:end]))
        if end == len(words):
            break
    return chunks


def process_document(document: dict) -> list:
    chunks = []
    for page in document["pages"]:
        page_number = page["page_number"]
        for number, text in enumerate(chunk_text(page["text"]), start=1):
            chunks.append({
                "id": f"{document['id']}:{page_number}:{number}",
                "project_id": document["project_id"], "document_id": document["id"],
                "file_name": document["file_name"], "page_number": page_number,
                "chunk_number": number, "text": text, "word_count": len(text.split()),
            })
    return chunks


def process_project(project_id: str) -> list:
    return [chunk for document in get_project_documents(project_id)
            for chunk in process_document(document)]


def save_project_chunks(project_id: str) -> list:
    if not re.fullmatch(r"[A-Za-z0-9_-]+", project_id):
        raise ValueError("Invalid project ID.")
    chunks = process_project(project_id)
    if not chunks:
        raise ValueError("No readable document content found.")
    CHUNKS_DIR.mkdir(parents=True, exist_ok=True)
    path = CHUNKS_DIR / f"{project_id}.json"
    temp = path.with_suffix(".tmp")
    data = {"project_id": project_id, "chunk_size": CHUNK_SIZE,
            "chunk_overlap": CHUNK_OVERLAP, "total_chunks": len(chunks),
            "processed_at": datetime.now(timezone.utc).isoformat(), "chunks": chunks}
    try:
        with temp.open("w", encoding="utf-8") as file:
            json.dump(data, file, indent=4, ensure_ascii=False)
        temp.replace(path)
    except OSError:
        temp.unlink(missing_ok=True)
        raise
    return chunks
