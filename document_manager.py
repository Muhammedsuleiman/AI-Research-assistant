"""Legacy JSON document manager: used only for migration and historical tests."""
import json, uuid, shutil, hashlib
from pathlib import Path
from datetime import datetime, timezone
from pdf_processor import extract_pdf, validate_pdf
BASE_DIR=Path(__file__).resolve().parent
UPLOAD_DIR=BASE_DIR/'uploads'
DOCUMENTS_FILE=BASE_DIR/'documents.json'

def load_documents():
    try: docs=json.loads(DOCUMENTS_FILE.read_text(encoding='utf-8'))
    except FileNotFoundError: return []
    if not isinstance(docs,list): raise ValueError('Invalid document list.')
    for d in docs:
        if not isinstance(d,dict) or not all(isinstance(d.get(k),str) for k in ('id','project_id','file_name','file_hash','stored_path','title','author','uploaded_at')): raise ValueError('Invalid document metadata.')
        pages=d.get('pages'); count=d.get('page_count')
        if not isinstance(pages,list) or type(count) is not int or count<1 or count!=len(pages): raise ValueError('Invalid document pages.')
        if any(not isinstance(p,dict) or p.get('page_number')!=i or not isinstance(p.get('text'),str) for i,p in enumerate(pages,1)): raise ValueError('Invalid page information.')
    return docs

def save_documents(docs):
    temp=DOCUMENTS_FILE.with_suffix('.tmp'); temp.write_text(json.dumps(docs,indent=4,ensure_ascii=False),encoding='utf-8'); temp.replace(DOCUMENTS_FILE)

def generate_file_hash(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(65536),b''): h.update(block)
    return h.hexdigest()

def get_project_documents(project_id): return [d for d in load_documents() if d['project_id']==project_id]

def upload_document(project_id,file_path):
    source=validate_pdf(file_path); docs=load_documents(); id=str(uuid.uuid4()); UPLOAD_DIR.mkdir(parents=True,exist_ok=True); dest=UPLOAD_DIR/f'{id}.pdf'
    try:
        shutil.copy2(source,dest); validate_pdf(dest); h=generate_file_hash(dest)
        if any(d['project_id']==project_id and d['file_hash']==h for d in docs): raise ValueError('This document already exists in this project.')
        pdf=extract_pdf(dest)
        record={**pdf,'id':id,'project_id':project_id,'file_name':source.name,'file_hash':h,'stored_path':dest.relative_to(BASE_DIR).as_posix(),'uploaded_at':datetime.now(timezone.utc).isoformat()}
        if record['title']==dest.stem: record['title']=source.stem
        save_documents(docs+[record]); return record
    except Exception: dest.unlink(missing_ok=True); raise
