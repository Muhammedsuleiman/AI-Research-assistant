"""Offline tests for the persistent research workflow."""
import json
import time

from fastapi.testclient import TestClient
import pymupdf
import pytest
from sqlalchemy import update

from api import app
import automatic_research as automatic
from database import migrate_records
import sqlite_repository as repo


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    database = tmp_path / 'research.db'
    migrate_records([], [], database)
    monkeypatch.setattr(repo, 'DB_FILE', database)
    monkeypatch.setattr(repo, 'UPLOAD_DIR', tmp_path / 'uploads')
    monkeypatch.setattr(repo, 'BASE_DIR', tmp_path)
    monkeypatch.setattr(automatic, 'ai_status', lambda: {'provider': 'gemini', 'model': 'mock-model'})
    monkeypatch.setattr(automatic.research, 'web_search', lambda _: [
        {'type': 'web', 'title': 'Web evidence', 'url': 'https://example.org/web', 'excerpt': 'Evidence'}])
    monkeypatch.setattr(automatic.research, 'openalex_search', lambda _: [
        {'type': 'academic', 'title': 'Academic evidence', 'url': 'https://example.org/paper', 'excerpt': 'Abstract'}])
    monkeypatch.setattr(automatic.research, 'generate', generate)
    return TestClient(app)


def generate(instructions, data, max_tokens=2400):
    if 'Plan research' in instructions:
        return json.dumps({'questions': ['What changes?'], 'web_queries': ['topic web'],
                           'academic_queries': ['topic academic']})
    return '## Findings\n' + '\n'.join(
        f"Finding from {source['title']} [{source['label']}]." for source in data['sources'])


def create(client, **extra):
    response = client.post('/api/v1/projects', json={
        'title': 'Research', 'topic': 'A research topic', 'description': 'Compare evidence.', **extra})
    assert response.status_code == 201, response.text
    return response.json()


def path(project):
    return f"/api/v1/projects/{project['id']}/research-jobs"


def test_automatic_project_pdf_and_isolation(workspace):
    project = create(workspace, auto_start=True, research={'depth': 'quick'})
    endpoint = path(project) + '/' + project['research_job']['id']
    assert workspace.post(path(project), json={}).status_code == 409
    assert workspace.get(endpoint).json()['status'] == 'queued'
    automatic.run_one()
    completed = workspace.get(endpoint).json()
    assert completed['status'] == 'completed', completed
    assert completed['plan']['executed_queries'] == {'web': ['topic web'], 'academic': ['topic academic']}
    assert {s['type'] for s in completed['result']['sources']} == {'web', 'academic'}
    pdf = workspace.get(endpoint + '/pdf')
    assert pdf.status_code == 200
    with pymupdf.open(stream=pdf.content, filetype='pdf') as document:
        assert len(document) >= 2
        assert 'Web evidence' in ''.join(page.get_text() for page in document)
    other = create(workspace)
    assert workspace.get(path(other) + '/' + completed['id'] + '/pdf').status_code == 404


def test_cancel_retry_and_interruption(workspace):
    project = create(workspace, auto_start=True)
    first = path(project) + '/' + project['research_job']['id']
    claimed = automatic.claim()
    assert workspace.post(first + '/cancel').json()['status'] == 'cancelled'
    with pytest.raises(automatic.JobStopped):
        automatic.execute(claimed)
    retry = workspace.post(first + '/retry')
    assert retry.status_code == 202
    second = path(project) + '/' + retry.json()['id']
    claimed = automatic.claim()
    with repo.connection(write=True) as conn:
        conn.execute(update(automatic.jobs).where(automatic.jobs.c.id == claimed['id'])
                     .values(deadline=time.time() - 1))
    assert automatic.claim() is None
    assert workspace.get(second).json()['status'] == 'failed'
    assert workspace.get(first).json()['status'] == 'cancelled'


def test_hybrid_uses_document_and_online_evidence(workspace):
    project = create(workspace)
    with pymupdf.open() as sample:
        sample.new_page().insert_text((72, 72), 'Document evidence.')
        content = sample.tobytes()
    response = workspace.post(f"/api/v1/projects/{project['id']}/documents",
                              files={'file': ('sample.pdf', content, 'application/pdf')})
    assert response.status_code == 201
    job = workspace.post(path(project), json={'mode': 'hybrid'}).json()
    automatic.run_one()
    result = workspace.get(path(project) + '/' + job['id']).json()
    assert result['status'] == 'completed', result
    assert {s['type'] for s in result['sources']} == {'document', 'web', 'academic'}


def test_invalid_citations_fail_without_publishing(workspace, monkeypatch):
    def invalid(instructions, data, max_tokens):
        if 'Plan research' in instructions:
            return generate(instructions, data, max_tokens)
        return 'Unsupported claim [S99].'

    monkeypatch.setattr(automatic.research, 'generate', invalid)
    project = create(workspace, auto_start=True)
    endpoint = path(project) + '/' + project['research_job']['id']
    automatic.run_one()
    assert workspace.get(endpoint).json()['status'] == 'failed'
    assert workspace.get(endpoint + '/pdf').status_code == 409

def test_document_mode_and_report_index(workspace, monkeypatch):
    import report_retrieval

    project = create(workspace, research={'mode': 'document'})
    with pymupdf.open() as sample:
        sample.new_page().insert_text((72, 72), 'Document evidence.')
        content = sample.tobytes()
    prefix = f"/api/v1/projects/{project['id']}"
    assert workspace.get(prefix + '/research-settings').json()['options']['mode'] == 'document'
    assert workspace.post(prefix + '/documents',
                          files={'file': ('sample.pdf', content, 'application/pdf')}).status_code == 201
    job = workspace.post(path(project), json={'mode': 'document'}).json()
    automatic.run_one()
    endpoint = path(project) + '/' + job['id']
    result = workspace.get(endpoint).json()
    assert result['status'] == 'completed', result
    assert {source['type'] for source in result['sources']} == {'document'}
    assert result['plan']['executed_queries'] == {'web': [], 'academic': []}
    monkeypatch.setattr(report_retrieval.research, 'embedding_configuration', lambda: ('mock', 'gemini:mock'))
    monkeypatch.setattr(report_retrieval.research, 'embed', lambda texts, _: [[1.0, 0.0] for _ in texts])
    assert workspace.post(endpoint + '/index').json()['new_embeddings'] >= 2
    assert workspace.post(endpoint + '/index').json()['new_embeddings'] == 0
    answer = workspace.post(endpoint + '/ask', json={'question': 'Document evidence'})
    assert answer.status_code == 200, answer.text
    assert {'document', 'generated_report'} <= {source['type'] for source in answer.json()['sources']}
    other = create(workspace)
    assert workspace.post(path(other) + '/' + job['id'] + '/index').status_code == 404


def test_lifespan_runs_queued_jobs(workspace):
    project = create(workspace, auto_start=True, research={'web': False})
    endpoint = path(project) + '/' + project['research_job']['id']
    with workspace as client:
        for _ in range(50):
            response = client.get(endpoint).json()
            if response['status'] == 'completed':
                break
            time.sleep(0.1)
    assert response['status'] == 'completed', response

def test_deep_runs_bounded_followup_discovery(workspace):
    project = create(workspace, auto_start=True, research={'depth': 'deep', 'web': False})
    automatic.run_one()
    result = workspace.get(path(project) + '/' + project['research_job']['id']).json()
    assert result['status'] == 'completed', result
    assert result['plan']['executed_queries']['academic'] == ['topic academic', 'A research topic What changes?']
    assert len(result['sources']) == 1
    pdf = workspace.get(path(project) + '/' + result['id'] + '/pdf')
    assert pdf.status_code == 200
    with pymupdf.open(stream=pdf.content, filetype='pdf') as document:
        assert 'Contents' in document[1].get_text()
        assert any(link.get('uri') == 'https://example.org/paper'
                   for page in document for link in page.get_links())
