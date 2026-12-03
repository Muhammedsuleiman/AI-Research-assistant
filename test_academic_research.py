"""Offline academic job acceptance tests against temporary SQLite storage."""
from copy import deepcopy
from io import BytesIO
import json
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from fastapi.testclient import TestClient
import pymupdf
import pytest

import academic_research as academic
from api import app
from database import migrate_records
from llm_service import AIServiceError
import sqlite_repository as repo


def structured_passages(text):
    from academic_quality import LABELS, citation_ids
    return json.dumps({'passages': [{'text': LABELS.sub('', chunk).replace(' .', '.').strip(),
                                    'source_ids': list(citation_ids(chunk))}
                                   for chunk in text.split('\n\n')]})


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    db = tmp_path / 'research.db'
    migrate_records([], [], db)
    monkeypatch.setattr(repo, 'DB_FILE', db)
    monkeypatch.setattr(repo, 'BASE_DIR', tmp_path)
    monkeypatch.setattr(repo, 'UPLOAD_DIR', tmp_path / 'uploads')
    monkeypatch.setenv('AI_PROVIDER', 'gemini')
    monkeypatch.setenv('APP_PASSWORD', '')
    monkeypatch.setenv('REQUIRE_AUTH', '0')
    client = TestClient(app)
    project = client.post('/api/v1/projects', json={
        'title': 'AI and cybersecurity', 'topic': 'The Impact of Artificial Intelligence on Cybersecurity',
        'description': 'Compare defensive uses and evidence limitations.'}).json()
    return client, '/api/v1/projects/' + project['id'] + '/academic-jobs'


@pytest.fixture
def synthetic(monkeypatch):
    calls = []
    outline = {
        'objectives': ['Compare AI uses in defensive security'], 'questions': ['What limits the evidence?'],
        'methodology': 'Secondary evidence synthesis',
        'terminology': ['Alert triage'],
        'chapters': [
            {'title': title, 'sections': [{'title': 'Evidence and limitations', 'objective': 'Compare published evidence',
                                          'target_words': 750}],
             'web_queries': [title + ' web'], 'academic_queries': [title + ' academic']}
            for title in ('Introduction', 'Literature review', 'Secondary methodology',
                          'Findings and discussion', 'Conclusion')
        ],
    }

    def generation(prompt, data, max_tokens=2400, *, response_schema=None):
        calls.append((prompt, data))
        if 'Return only JSON' in prompt:
            assert response_schema is not None
            return json.dumps(outline)
        if 'Write a concise abstract' in prompt:
            return 'This secondary evidence synthesis discusses alert triage and limitations of available evidence.'
        if 'defence preparation' in prompt:
            return 'What limitations apply to alert triage? [S1]'
        source = data['sources'][0]
        text = 'Available evidence concerns alert triage and has scope limitations [' + source['id'] + '].'
        return structured_passages(text) if response_schema else text

    def web(query):
        return [{'title': 'Synthetic web result', 'url': 'https://example.org/alert?utm_source=fixture#details',
                 'type': 'web', 'evidence': 'search excerpt', 'excerpt': 'Alert triage evidence is limited.'}]

    def paper(query):
        return [{'title': 'Synthetic open study', 'url': 'https://doi.org/10.1234/fixture',
                 'doi': '10.1234/FIXTURE', 'authors': ['Sam Example'], 'year': 2024, 'type': 'academic',
                 'evidence': 'abstract', 'excerpt': 'Alert triage is an illustrative topic.'}]

    monkeypatch.setattr(academic.research, 'generate', generation)
    monkeypatch.setattr(academic.research, 'web_search', web)
    monkeypatch.setattr(academic.research, 'openalex_search', paper)
    monkeypatch.setattr(academic.research, 'embed', lambda texts, _: [[1.0, 0.0] for _ in texts])
    return calls


def test_reviewed_50_page_target_acceptance(workspace, synthetic):
    client, path = workspace
    config = {'target_pages': 50, 'consent': True, 'formatting': {'student': 'Private Cover Name'}}
    estimate = client.post(path + '/estimate', json=config).json()
    assert estimate['requested_pages'] == 50 and estimate['estimated_words'] > 10000
    job = client.post(path, json=config).json()
    endpoint = path + '/' + job['id']
    assert client.post(path, json=config).status_code == 409
    academic.run_one()
    job = client.get(endpoint).json()
    assert job['status'] == 'awaiting_outline_approval', job
    assert len(synthetic) == 1
    updated = job['outline']
    updated['chapters'][0]['title'] = 'Introduction revised'
    assert client.put(endpoint + '/outline', json=updated).status_code == 200
    assert client.post(endpoint + '/actions/approve').status_code == 200
    academic.run_one()
    job = client.get(endpoint).json()
    assert job['status'] == 'completed', job
    assert job['summary']['length_note']
    assert job['checkpoint']['usage']['web_requests'] == 5
    assert job['checkpoint']['usage']['academic_requests'] == 5
    assert len(job['checkpoint']['chapters']) == 5
    assert all('Private Cover Name' not in json.dumps(data) for _, data in synthetic)
    assert any('Introduction revised' == data.get('chapter') for _, data in synthetic)
    docx = client.get(endpoint + '/exports/docx')
    assert docx.status_code == 200
    with ZipFile(BytesIO(docx.content)) as archive:
        xml = archive.read('word/document.xml')
        ET.fromstring(xml)
        for value in (b'Private Cover Name', b'Introduction revised', b'w:fldSimple', b'Synthetic web result'):
            assert value in xml
    pdf = client.get(endpoint + '/exports/pdf')
    with pymupdf.open(stream=pdf.content, filetype='pdf') as document:
        assert len(document) == job['summary']['pdf_pages']
        assert len(document) < 50
        text = ''.join(page.get_text() for page in document)
        assert 'References' in text and 'Contents' in text and 'Introduction revised' in text
        assert any(link.get('uri', '').startswith('https://example.org/') for p in document for link in p.get_links())
    other = client.post('/api/v1/projects', json={'title': 'Other', 'topic': 'Other', 'description': 'Other'}).json()
    assert client.get(f"/api/v1/projects/{other['id']}/academic-jobs/{job['id']}/exports/pdf").status_code == 404
    ask = client.post(endpoint + '/ask', json={'question': 'Suggest defence questions about alert triage', 'mode': 'semantic'})
    assert ask.status_code == 200
    assert 'S1' in ask.json()['cited_sources']


def test_resume_and_edit_preserve_versions(workspace, synthetic, monkeypatch):
    client, path = workspace
    job = client.post(path, json={'consent': True, 'auto_approve': True}).json()
    endpoint = path + '/' + job['id']
    assert client.post(endpoint + '/actions/pause').json()['status'] == 'paused'
    academic.run_one()
    assert synthetic == []
    assert client.post(endpoint + '/actions/resume').status_code == 200
    generate = academic.research.generate

    def fail(prompt, data, max_tokens, **options):
        if 'Write this section' in prompt and data['chapter'] == 'Literature review':
            raise AIServiceError(429, 'Mock quota exhausted.')
        return generate(prompt, data, max_tokens, **options)

    monkeypatch.setattr(academic.research, 'generate', fail)
    academic.run_one()
    failed = client.get(endpoint).json()
    assert failed['status'] == 'failed', failed
    preserved = deepcopy(failed['checkpoint']['chapters']['1']['1'][0])
    monkeypatch.setattr(academic.research, 'generate', generate)
    client.post(endpoint + '/actions/resume').raise_for_status()
    academic.run_one()
    job = client.get(endpoint).json()
    assert job['status'] == 'completed', job
    assert job['checkpoint']['chapters']['1']['1'] == [preserved]
    section = endpoint + '/chapters/1/sections/1'
    assert client.patch(section, json={'expected_version': 1, 'text': 'Claim [A999]'}).status_code == 502
    edit = {'expected_version': 1, 'text': 'User-reviewed evidence [' + preserved['citations'][0] + '].'}
    assert client.patch(section, json=edit).status_code == 200
    academic.run_one()
    job = client.get(endpoint).json()
    assert job['status'] == 'completed'
    assert len(job['checkpoint']['chapters']['1']['1']) == 2
    assert client.patch(section, json=edit).status_code == 409
    assert client.patch(section, json={'expected_version': 2}).status_code == 200
    academic.run_one()
    assert len(client.get(endpoint).json()['checkpoint']['chapters']['1']['1']) == 3


def test_validation_and_cancellation(workspace, synthetic):
    client, path = workspace
    for payload in ({}, {'consent': False}, {'consent': True, 'target_pages': 151},
                    {'consent': True, 'target_words': 199}, {'consent': True, 'level': 'unknown'}):
        assert client.post(path, json=payload).status_code == 422
    job = client.post(path, json={'consent': True, 'document_type': 'literature_review'}).json()
    endpoint = path + '/' + job['id']
    assert client.post(endpoint + '/actions/cancel').json()['status'] == 'cancelled'
    academic.run_one()
    assert synthetic == []


def test_source_identity_deduplicates_doi_and_tracking_parameters():
    assert academic.source_identity({'doi': '10.1234/TEST'}) == academic.source_identity(
        {'url': 'https://doi.org/10.1234/test'})
    assert academic.source_identity({'url': 'https://example.org/article?utm_campaign=x&item=5#p4'}) == (
        academic.source_identity({'url': 'http://example.org/article/?item=5'}))

def test_local_input_previews(workspace):
    client, path = workspace
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((72, 72), 'Use 12 pt font and 25 mm margins.')
        response = client.post(path + '/preview/guidelines',
                               files={'file': ('instructions.pdf', pdf.tobytes(), 'application/pdf')})
    assert response.status_code == 200
    assert response.json()['possible_requirements'] == ['Use 12 pt font and 25 mm margins.']
    csv = client.post(path + '/preview/csv', files={'file': ('sample.csv', b'Score,Name\n2,Example\n4,Demo\n,Test\n')})
    assert csv.json()['columns'][0] == {'name': 'Score', 'present': 2, 'missing': 1,
                                         'minimum': 2.0, 'maximum': 4.0, 'mean': 3.0}
    invalid = client.post(path + '/preview/guidelines', files={'file': ('broken.docx', b'bad zip')})
    assert invalid.status_code == 422


def test_pre_existing_projects_survive_academic_schema(workspace):
    client, path = workspace
    project_path = path.removesuffix('/academic-jobs')
    before = client.get(project_path).json()
    assert client.get(path).json() == {'jobs': []}
    assert client.get(project_path).json() == before

def test_long_form_pagination_and_docx_text(workspace, synthetic, monkeypatch):
    client, path = workspace
    standard = academic.research.generate

    def long_fixture(prompt, data, max_tokens, **options):
        if 'Return only JSON' in prompt:
            outline = json.loads(standard(prompt, data, max_tokens, **options))
            for chapter in outline['chapters']:
                chapter['sections'] = [
                    {'title': f'Synthetic section {index}', 'objective': f'Exercise section {index} layout',
                     'target_words': 700} for index in range(1, 5)]
            return json.dumps(outline)
        if 'Write this section' not in prompt:
            return standard(prompt, data, max_tokens, **options)
        # Synthetic layout load only. A unique paragraph prefix prevents accidental
        # deduplication and keeps production screenshot material separate.
        section = data['section']['title']
        chapter = data['chapter']
        citation = data['sources'][0]['id']
        sentence = 'This synthetic paragraph is a layout fixture for academic pagination and editable document exports. '
        return structured_passages('\n\n'.join(
            f'{chapter} {section} paragraph {i}. ' + sentence * 6 + f'[{citation}].'
            for i in range(1, 9)))

    monkeypatch.setattr(academic.research, 'generate', long_fixture)
    config = {'target_pages': 50, 'consent': True, 'auto_approve': True}
    job = client.post(path, json=config).json()
    endpoint = path + '/' + job['id']
    academic.run_one()
    result = client.get(endpoint).json()
    assert result['status'] == 'completed', result.get('error')
    assert result['summary']['actual_words'] > 13500
    assert 40 <= result['summary']['pdf_pages'] <= 55
    assert sum(len(sections) for sections in result['checkpoint']['chapters'].values()) == 20
    assert result['checkpoint']['usage']['generation_calls'] == 42
    docx = client.get(endpoint + '/exports/docx').raise_for_status()
    with ZipFile(BytesIO(docx.content)) as package:
        document = ET.fromstring(package.read('word/document.xml'))
        paragraphs = list(document.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p'))
        assert len(paragraphs) > 160
    print(f"Synthetic layout load rendered {result['summary']['pdf_pages']} PDF pages and "
          f"{result['summary']['actual_words']} words across 20 sections.")

def test_invalid_plan_accepts_reviewed_outline_without_another_planner_call(workspace, synthetic, monkeypatch):
    client, path = workspace
    monkeypatch.setenv('ACADEMIC_MAX_AI_CALLS', '6')
    generate = academic.research.generate

    def invalid_plan(prompt, data, max_tokens, **options):
        if 'Return only JSON' in prompt:
            assert 'at most 2 sections' in prompt
            assert 'Use five chapters' not in prompt
            return '{}'
        return generate(prompt, data, max_tokens, **options)

    monkeypatch.setattr(academic.research, 'generate', invalid_plan)
    job = client.post(path, json={'consent': True}).raise_for_status().json()
    endpoint = path + '/' + job['id']
    academic.run_one()
    assert client.get(endpoint).json()['status'] == 'failed'
    outline = {
        'objectives': ['Compare alert triage evidence'], 'questions': ['What limits alert triage?'],
        'methodology': 'Secondary evidence synthesis', 'terminology': [],
        'chapters': [{'title': 'Alert triage', 'web_queries': ['triage web'],
                      'academic_queries': ['triage literature'], 'sections': [
                          {'title': 'Evidence', 'objective': 'Review limitations', 'target_words': 350}]}],
    }
    assert client.put(endpoint+'/outline', json=outline).raise_for_status().json()['status'] == 'awaiting_outline_approval'
    client.post(endpoint+'/actions/approve').raise_for_status()
    academic.run_one()
    document = client.get(endpoint).raise_for_status().json()
    assert document['status'] == 'completed', document['error']
    assert document['checkpoint']['usage']['generation_calls'] == 4


def test_grouped_citation_ids_are_parsed_and_unknown_members_are_rejected():
    sources = [{'id': 'Aabc1'}, {'id': 'Aabc2'}]
    assert academic.checked_text('Supported claim [Aabc1, Aabc2].', sources) == ['Aabc1', 'Aabc2']
    with pytest.raises(AIServiceError, match='unknown evidence'):
        academic.checked_text('Mixed claim [Aabc1; A999].', sources)

def test_structured_gemini_outline_completes_job_within_call_cap(workspace, monkeypatch):
    import httpx
    import llm_service

    client, path = workspace
    monkeypatch.setenv('GEMINI_API_KEY', 'synthetic-test-key')
    monkeypatch.setenv('ACADEMIC_MAX_AI_CALLS', '6')
    source = {'title': 'Illustrative triage source', 'url': 'https://example.org/evidence',
              'type': 'web', 'evidence': 'search excerpt', 'excerpt': 'Alert triage uses analyst review.'}
    monkeypatch.setattr(academic.research, 'web_search', lambda query: [source])
    section = {'title': 'Evidence', 'objective': 'Describe available evidence', 'target_words': 350}
    outline = {'objectives': ['Assess alert triage'], 'questions': ['What is known about triage?'],
               'methodology': 'Secondary evidence review', 'terminology': ['Alert triage'],
               'chapters': [{'title': title, 'sections': [section, {**section, 'title': 'Additional section'}],
                             'web_queries': [title], 'academic_queries': []}
                            for title in ('Alert triage', 'Evidence limitations')]}
    requests = []

    json_module = json

    def fake_post(url, *, headers, json, timeout):
        assert url.startswith('https://generativelanguage.googleapis.com/')
        payload = json
        requests.append(payload)
        instruction = payload['systemInstruction']['parts'][0]['text']
        config = payload['generationConfig']
        if len(requests) == 1:
            assert config['responseMimeType'] == 'application/json'
            schema = config['responseJsonSchema']
            assert schema['properties']['chapters']['maxItems'] == 2
            assert schema['$defs']['ChapterPlan']['properties']['sections']['maxItems'] == 2
            assert 'maxLength' not in str(schema)
            assert 'schema' not in json_module.loads(payload['contents'][0]['parts'][0]['text'])
            text = json_module.dumps(outline)
            split = text.index('Assess') + 3
            parts = [{'thought': True, 'text': 'Planning'}, {'text': text[:split]}, {'text': text[split:]}]
        else:
            if 'Write this section' in instruction:
                allowed = config['responseJsonSchema']['properties']['passages']['items']['properties']['source_ids']
                assert allowed['items']['enum']
            else:
                assert 'responseJsonSchema' not in config
            data = json_module.loads(payload['contents'][0]['parts'][0]['text'])
            if 'Write a concise abstract' in instruction:
                text = 'A secondary review of analyst oversight.'
            else:
                text = f"Analysts review alert triage decisions [{data['sources'][0]['id']}]."
            parts = [{'text': structured_passages(text) if 'Write this section' in instruction else text}]
        return httpx.Response(200, json={'candidates': [{'finishReason': 'STOP', 'content': {'parts': parts}}]})

    monkeypatch.setattr(llm_service.httpx, 'post', fake_post)
    job = client.post(path, json={'consent': True, 'auto_approve': True, 'target_pages': 8,
                                  'academic': False}).raise_for_status().json()
    academic.run_one()
    result = client.get(path + '/' + job['id']).raise_for_status().json()
    assert result['status'] == 'completed', result['error']
    assert len(requests) == 6
    assert [len(chapter['sections']) for chapter in result['outline']['chapters']] == [1, 1]

@pytest.mark.parametrize(('payload', 'message'), [
    ({'promptFeedback': {'blockReason': 'SAFETY', 'blockReasonMessage': 'private response'}}, 'blocked the prompt'),
    ({'candidates': [{'finishReason': 'SAFETY'}]}, 'blocked the generated response'),
    ({'candidates': []}, 'no generation candidates'),
    ({'candidates': [{'finishReason': 'MAX_TOKENS', 'content': {'parts': []}}]}, 'output token limit'),
    ({'candidates': [{'finishReason': 'STOP', 'content': {'parts': [{'thought': True, 'text': 'private response'}]}}]}, 'empty text'),
    ({'candidates': [{'finishReason': 'STOP', 'content': {'parts': 'private response'}}]}, 'malformed generation response'),
    ({'candidates': [{'finishReason': 'private response'}]}, 'stopped before completing'),
])
def test_gemini_safe_response_diagnostics(payload, message):
    import llm_service
    with pytest.raises(llm_service.AIServiceError, match=message) as error:
        llm_service.gemini_text(payload)
    assert error.value.status_code == 502
    assert 'private response' not in str(error.value)


def test_search_budget_covers_both_chapters_and_sources(workspace, synthetic, monkeypatch):
    client, path = workspace
    monkeypatch.setenv('ACADEMIC_MAX_SEARCHES', '4')
    calls = []

    def record(search, kind):
        def wrapped(query):
            calls.append((kind, query))
            return search(query)
        return wrapped

    monkeypatch.setattr(academic.research, 'web_search', record(academic.research.web_search, 'web'))
    monkeypatch.setattr(academic.research, 'openalex_search', record(academic.research.openalex_search, 'academic'))
    job = client.post(path, json={'consent': True}).raise_for_status().json()
    endpoint = path + '/' + job['id']
    academic.run_one()
    outline = client.get(endpoint).json()['outline']
    outline['chapters'] = outline['chapters'][:2]
    for chapter in outline['chapters']:
        chapter['web_queries'].append(chapter['title'] + ' extra web')
        chapter['academic_queries'].append(chapter['title'] + ' extra academic')
    client.put(endpoint + '/outline', json=outline).raise_for_status()
    client.post(endpoint + '/actions/approve').raise_for_status()
    academic.run_one()
    result = client.get(endpoint).json()
    assert result['status'] == 'completed', result['error']
    assert calls == [('web', 'Introduction web'), ('academic', 'Introduction academic'),
                     ('academic', 'Literature review academic'), ('web', 'Literature review web')]
    assert all({source['type'] for source in group} == {'web', 'academic'}
               for group in result['checkpoint']['evidence'].values())

def test_offline_quality_review_filters_drift_and_flags_claims():
    from academic_quality import abstract_text, review_section, terms

    supported = 'Human analysts review uncertain alerts before escalating cases [Aabc1].'
    exaggerated = 'Human analysts improved escalation accuracy by 82% during the trial [Aabc1].'
    drift = (
        'Benchmark validation metrics and dataset sampling define model evaluation. The benchmark '
        'uses test datasets and metrics to measure validation across distinct scenarios and monitoring '
        'conditions represented in the source [Aabc1].'
    )
    uncited = 'Analyst staffing increases operational resilience under demanding conditions.'
    broad = 'All analysts review uncertain alerts before escalating cases [Aabc1].'
    original = '\n\n'.join((supported, exaggerated, broad, drift, uncited))
    text, flags = review_section(original, terms('human analysts oversight alert escalation'),
        [terms('benchmark validation metrics dataset model evaluation sampling')],
        {'Aabc1': {'excerpt': 'Human analysts review uncertain alerts before escalating cases.'}})
    assert text == original
    assert ('outline_drift', drift[:180]) in flags
    assert ('check_claim_support', exaggerated) in flags
    assert ('check_claim_support', broad) in flags
    assert ('no_sentence_citation', uncited) in flags
    draft = '**Abstract**\n' + supported.replace(' [Aabc1]', '') + '\n\n### Chapter Two\n' + drift
    cleaned, adjusted = abstract_text(draft, [original])
    assert adjusted and 'Chapter Two' not in cleaned and 'Human analysts review' not in cleaned


def test_offline_quality_flags_are_visible_in_both_exports(workspace, synthetic, monkeypatch):
    client, path = workspace
    generate = academic.research.generate

    def questionable(prompt, data, max_tokens=2400, **options):
        if 'Write this section' in prompt:
            source = data['sources'][0]['id']
            return structured_passages(f'Analysts reduced alerts by 94% across every operational environment [{source}].')
        if 'Write a concise abstract' in prompt:
            return ('**Abstract**\nAnalysts reduced alerts by 94% across every operational environment.'
                    '\n\n### Chapter Two\nRepeated chapter material.')
        return generate(prompt, data, max_tokens, **options)

    monkeypatch.setattr(academic.research, 'generate', questionable)
    job = client.post(path, json={'consent': True, 'auto_approve': True}).raise_for_status().json()
    endpoint = path + '/' + job['id']
    academic.run_one()
    result = client.get(endpoint).raise_for_status().json()
    assert result['status'] == 'completed', result['error']
    assert result['summary']['abstract_adjusted']
    assert any(item['code'] == 'check_claim_support'
               for section in result['summary']['section_review'] for item in section['findings'])
    pdf = client.get(endpoint + '/exports/pdf').raise_for_status().content
    with pymupdf.open(stream=pdf, filetype='pdf') as document:
        assert any('Evidence and outline review' in page.get_text() for page in document)
    docx = client.get(endpoint + '/exports/docx').raise_for_status().content
    with ZipFile(BytesIO(docx)) as package:
        text = package.read('word/document.xml')
        assert b'Evidence and outline review' in text
        assert b'Repeated chapter material' not in text


def test_heading_drift_is_visible_and_abstract_assurance_is_flagged():
    from academic_quality import review_abstract, review_section, terms

    writing = '# Benchmark design and validation\n\nAnalysts inspect alerts and review escalations.'
    text, findings = review_section(writing, terms('analyst supervision and governance'),
        [terms('benchmark design and validation datasets')], {})
    assert text == writing
    assert ('outline_drift', '# Benchmark design and validation') in findings
    source = {'excerpt': 'Analysts review alerts before escalation and inspect uncertain results.'}
    abstract = ('Analysts review alerts before escalation. '
                'Analysts review alerts before escalation, ensuring false positives are eliminated.')
    findings = review_abstract(abstract, [source])
    assert len(findings) == 1 and 'ensuring' in findings[0]['excerpt']

@pytest.mark.parametrize(('source_ids', 'error'), [
    ([], 'missing citation IDs'),
    (['A999'], 'unknown chapter evidence'),
])
def test_chapter_citation_failure_preserves_completed_chapters(workspace, synthetic, monkeypatch, source_ids, error):
    client, path = workspace
    generate = academic.research.generate

    def invalid_second_chapter(prompt, data, max_tokens=2400, **options):
        if 'Write this section' in prompt and data['chapter'] == 'Literature review':
            schema = options['response_schema']
            allowed = schema['properties']['passages']['items']['properties']['source_ids']['items']['enum']
            assert allowed == [source['id'] for source in data['sources']]
            return json.dumps({'passages': [{'text': 'A claim about evidence.', 'source_ids': source_ids}]})
        return generate(prompt, data, max_tokens, **options)

    monkeypatch.setattr(academic.research, 'generate', invalid_second_chapter)
    job = client.post(path, json={'consent': True, 'auto_approve': True}).raise_for_status().json()
    endpoint = path + '/' + job['id']
    academic.run_one()
    failed = client.get(endpoint).raise_for_status().json()
    assert failed['status'] == 'failed' and error in failed['error']
    assert 'A999' not in failed['error']
    first = failed['checkpoint']['chapters']['1']['1'][0]
    assert not failed['checkpoint']['chapters'].get('2', {}).get('1')
    assert client.get(endpoint + '/exports/pdf').status_code == 409

    monkeypatch.setattr(academic.research, 'generate', generate)
    client.post(endpoint + '/actions/resume').raise_for_status()
    academic.run_one()
    completed = client.get(endpoint).raise_for_status().json()
    assert completed['status'] == 'completed', completed['error']
    assert completed['checkpoint']['chapters']['1']['1'] == [first]
    assert completed['checkpoint']['chapters']['2']['1'][0]['citations']
