from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import pymupdf
import document_manager as dm
with TemporaryDirectory() as folder:
    root=Path(folder)
    with patch.multiple(dm,BASE_DIR=root,UPLOAD_DIR=root/'uploads',DOCUMENTS_FILE=root/'documents.json'):
        path=root/'sample.pdf'
        with pymupdf.open() as pdf:
            pdf.new_page().insert_text((72,72),'Artificial Intelligence Research'); pdf.save(str(path))
        assert dm.load_documents()==[]
        doc=dm.upload_document('p1',path); assert doc['page_count']==1
        assert path.exists()
        assert (root/doc['stored_path']).is_file()
        assert 'Artificial Intelligence' in doc['pages'][0]['text']
        assert dm.load_documents()==[doc]
        try: dm.upload_document('p1',path)
        except ValueError as e: assert 'already exists' in str(e)
        else: raise AssertionError('Duplicate accepted')
        assert dm.get_project_documents('p2')==[]
        assert len(list(dm.UPLOAD_DIR.glob('*.pdf')))==1
        other=dm.upload_document('p2',path); assert other['id']!=doc['id'] and len(dm.load_documents())==2
print('All 10 document manager tests passed!')
