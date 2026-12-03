"""Bounded local previews for academic handouts and data."""
import csv
from io import BytesIO, StringIO
import math
from pathlib import Path
import re
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

import pymupdf

from academic_export import W
from llm_service import AIServiceError

MAX_PREVIEW_BYTES = 4 * 1024 * 1024


def guideline_preview(filename, data):
    suffix = Path(filename).suffix.lower()
    try:
        if suffix == '.pdf':
            if not data.startswith(b'%PDF-'):
                raise ValueError('Invalid PDF signature.')
            with pymupdf.open(stream=data, filetype='pdf') as document:
                if document.needs_pass:
                    raise ValueError('Encrypted PDF.')
                chunks = [document[i].get_text()[:3000] for i in range(min(20, len(document)))]
        elif suffix == '.docx':
            with ZipFile(BytesIO(data)) as archive:
                entry = archive.getinfo('word/document.xml')
                if entry.file_size > MAX_PREVIEW_BYTES:
                    raise ValueError('DOCX document XML exceeds its limit.')
                raw = archive.read(entry).decode('utf-8-sig')
                if '<!DOCTYPE' in raw.upper() or '<!ENTITY' in raw.upper():
                    raise ValueError('XML declarations are unsupported.')
                source = ElementTree.fromstring(raw)
                chunks = [node.text or '' for node in source.iter(f'{{{W}}}t')]
        else:
            raise ValueError('Unsupported format.')
    except (ValueError, RuntimeError, KeyError, BadZipFile, ElementTree.ParseError) as error:
        raise AIServiceError(422, 'Upload a readable PDF or DOCX guideline file.') from error
    text = '\n'.join(chunks)[:18000].strip()
    if not text:
        raise AIServiceError(422, 'No selectable guideline text was found.')
    matches = [line.strip()[:350] for line in text.splitlines() if
               re.search(r'font|margin|spac(?:ing|ed)|paper|numbering|citation|align', line, re.I)]
    return {'excerpt': text, 'possible_requirements': matches[:40]}


def csv_profile(filename, data):
    if Path(filename).suffix.lower() != '.csv':
        raise AIServiceError(422, 'Upload a UTF-8 CSV file for the local dataset preview.')
    try:
        rows = csv.reader(StringIO(data.decode('utf-8-sig'), newline=''), strict=True)
        headings = next(rows)
        if not 1 <= len(headings) <= 40 or len(set(headings)) != len(headings) or any(
                not field.strip() or len(field) > 100 for field in headings):
            raise ValueError('Invalid column headings.')
        columns = [[] for _ in headings]
        count = 0
        for row in rows:
            count += 1
            if count > 20000 or len(row) != len(headings):
                raise ValueError('Invalid row count or width.')
            for column, value in zip(columns, row):
                column.append(value.strip())
    except (ValueError, csv.Error, StopIteration) as error:
        raise AIServiceError(422, 'CSV needs up to 40 unique column headers and 20,000 consistent rows.') from error
    summaries = []
    for heading, cells in zip(headings, columns):
        values = [value for value in cells if value]
        result = {'name': heading, 'present': len(values), 'missing': count - len(values)}
        try:
            numbers = [float(value) for value in values]
            if numbers and all(map(math.isfinite, numbers)):
                result.update(minimum=min(numbers), maximum=max(numbers),
                              mean=math.fsum(number / len(numbers) for number in numbers))
        except (ValueError, OverflowError):
            pass
        summaries.append(result)
    return {'rows': count, 'columns': summaries, 'method': 'Deterministic CSV profile of the uploaded sample'}
