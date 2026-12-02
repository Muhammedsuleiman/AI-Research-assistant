from tempfile import TemporaryDirectory
from pathlib import Path
import pymupdf
from pdf_processor import extract_pdf
with TemporaryDirectory() as folder:
    path=Path(folder)/'sample.pdf'
    with pymupdf.open() as pdf:
        for s in ['Artificial intelligence','Machine learning']: pdf.new_page().insert_text((72,72),s)
        pdf.save(str(path))
    d=extract_pdf(path)
    assert d['file_name']=='sample.pdf'; print('Test 1: PDF reading - PASSED')
    assert d['page_count']==2; print('Test 2: Page count - PASSED')
    assert 'Artificial intelligence' in d['pages'][0]['text']; print('Test 3: Text extraction - PASSED')
    assert [p['page_number'] for p in d['pages']]==[1,2]; print('Test 4: Page numbering - PASSED')
    try: extract_pdf(Path(folder)/'missing.pdf')
    except FileNotFoundError: pass
    else: raise AssertionError('Missing PDF accepted')
    print('Test 5: Missing file - PASSED')
    invalid=Path(folder)/'sample.txt'; invalid.write_text('text')
    try: extract_pdf(invalid)
    except ValueError: pass
    else: raise AssertionError('Invalid file accepted')
    print('Test 6: Invalid file type - PASSED')
print('All 6 PDF processor tests passed!')
