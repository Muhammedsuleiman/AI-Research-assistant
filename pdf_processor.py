"""Read bounded, text-based PDFs from memory to avoid Windows file locks."""
from pathlib import Path
import pymupdf
MAX_FILE_SIZE=50*1024*1024

def validate_pdf(file_path):
    path=Path(file_path)
    if not path.exists(): raise FileNotFoundError('PDF file does not exist.')
    if not path.is_file() or path.suffix.lower()!='.pdf': raise ValueError('Only PDF files are supported.')
    if not 0<path.stat().st_size<=MAX_FILE_SIZE: raise ValueError('PDF is empty or exceeds 50 MB.')
    return path

def extract_pdf(file_path):
    path=validate_pdf(file_path)
    with path.open('rb') as f: data=f.read(MAX_FILE_SIZE+1)
    if not 0<len(data)<=MAX_FILE_SIZE: raise ValueError('Invalid PDF size.')
    try:
        with pymupdf.open(stream=data,filetype='pdf') as pdf:
            if not pdf.is_pdf or pdf.needs_pass or not pdf.page_count: raise ValueError('Invalid or encrypted PDF.')
            metadata=pdf.metadata or {}
            pages=[{'page_number':i,'text':page.get_text().strip()} for i,page in enumerate(pdf,1)]
    except pymupdf.FileDataError as e: raise ValueError('The PDF is damaged or unreadable.') from e
    if not any(p['text'] for p in pages): raise ValueError('No readable text found. Scanned PDFs may require OCR.')
    return {'file_name':path.name,'file_size':len(data),'title':metadata.get('title') or path.stem,'author':metadata.get('author') or 'Unknown','page_count':len(pages),'pages':pages}
