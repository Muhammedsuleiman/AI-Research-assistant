"""Prepare fresh or existing project without reimporting stale JSON backups."""
from database import DB_FILE, DATA_DIR, migrate_records, read_database
from pathlib import Path
from research_service import ensure_tables


def main():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if DB_FILE.exists():
        snapshot = read_database()
        print('Existing SQLite database preserved.')
    else:
        # Legacy JSON, if present, is imported only when no database exists.
        import storage, document_manager
        storage.DATA_FILE = DATA_DIR / 'projects.json'
        document_manager.DOCUMENTS_FILE = DATA_DIR / 'documents.json'
        p, d = storage.load_projects(), document_manager.load_documents()
        if not p and not d and (DATA_DIR / 'uploads').exists() and any((DATA_DIR / 'uploads').iterdir()):
            raise RuntimeError('Uploads exist but database and JSON records are missing. Restore your database backup first.')
        migrate_records(p,d)
        snapshot = read_database()
        print('SQLite database initialized.')
    ensure_tables()
    print('Projects:',len(snapshot['projects']),'Documents:',len(snapshot['documents']))
    missing=[]
    for d in snapshot['documents']:
        if not (DATA_DIR / d['stored_path']).is_file(): missing.append(d['file_name'])
    if missing: print('Warning: stored PDF files missing:', ', '.join(missing))
    print('READY — start Uvicorn and open /dashboard.')

if __name__=='__main__': main()
