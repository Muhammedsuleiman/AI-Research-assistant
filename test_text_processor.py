import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import text_processor as t
assert t.clean_text('  A   B\n C ')=='A B C'
assert t.chunk_text(' ')==[]
assert t.chunk_text('A B',5,1)==['A B']
assert t.chunk_text('one two three four five six seven eight',4,1)==['one two three four','four five six seven','seven eight']
try: t.chunk_text('A',5,5)
except ValueError: pass
else: raise AssertionError('Invalid overlap')
d={'id':'d1','project_id':'p1','file_name':'test.pdf','pages':[{'page_number':1,'text':'AI research'},{'page_number':2,'text':'ML research'}]}
r=t.process_document(d)
assert len(r)==2
assert [c['page_number'] for c in r]==[1,2]
assert r[0]['document_id']=='d1' and r[0]['project_id']=='p1' and r[0]['file_name']=='test.pdf'
assert r[0]['id']!=r[1]['id'] and t.process_document(d)==r
with TemporaryDirectory() as folder, patch.object(t,'CHUNKS_DIR',Path(folder)/'chunks'), patch.object(t,'get_project_documents',return_value=[d]):
    assert t.process_project('p1')==r
    assert t.save_project_chunks('p1')==r
    assert json.loads((Path(folder)/'chunks/p1.json').read_text())['chunks']==r
with patch.object(t,'get_project_documents',return_value=[]):
    try: t.save_project_chunks('p1')
    except ValueError: pass
    else: raise AssertionError('Empty accepted')
print('All 11 text processor tests passed!')
