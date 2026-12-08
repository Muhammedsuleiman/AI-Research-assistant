"""Verify portability and private object storage without contacting external providers."""
from io import BytesIO

from fastapi.testclient import TestClient
import pymupdf
import pytest
from sqlalchemy.dialects import postgresql, sqlite

import academic_research as academic
from api import app
import artifact_storage as artifacts
import automatic_research as automatic
import database
import sqlite_repository as repo


def test_postgres_url_uses_psycopg_tls_and_direct_migrations(monkeypatch):
    monkeypatch.setenv('DATABASE_URL', 'postgresql://user:sample@branch-pooler.example.org/research')
    monkeypatch.setenv('DATABASE_URL_UNPOOLED', 'postgresql://user:sample@branch.example.org/research?sslmode=verify-full')
    url = database.postgres_url()
    assert url.drivername == 'postgresql+psycopg' and url.query['sslmode'] == 'require'
    assert database.postgres_url(direct=True).host == 'branch.example.org'
    monkeypatch.setenv('DATABASE_URL_UNPOOLED', '')
    with pytest.raises(RuntimeError, match='direct Neon URL'):
        database.postgres_url(direct=True)


def test_backend_specific_upsert():
    from types import SimpleNamespace
    from research_service import embedding_table

    for dialect in (sqlite.dialect(), postgresql.dialect()):
        connection = SimpleNamespace(dialect=dialect)
        statement = database.upsert(connection, embedding_table).on_conflict_do_nothing()
        assert 'ON CONFLICT DO NOTHING' in str(statement.compile(dialect=dialect))


@pytest.fixture
def object_workspace(tmp_path, monkeypatch):
    monkeypatch.setenv('RESEARCH_DB_BACKEND', 'sqlite')
    monkeypatch.setenv('RESEARCH_STORAGE_BACKEND', 'neon')
    monkeypatch.setenv('APP_PASSWORD', '')
    monkeypatch.setenv('REQUIRE_AUTH', '0')
    db = tmp_path / 'research.db'
    database.migrate_records([], [], db)
    monkeypatch.setattr(repo, 'DB_FILE', db)
    monkeypatch.setattr(repo, 'BASE_DIR', tmp_path)
    monkeypatch.setattr(repo, 'UPLOAD_DIR', tmp_path / 'uploads')
    objects = {}

    def request(operation, *, Bucket, Key=None, Body=None, **kwargs):
        if operation == 'put_object':
            assert Bucket in ('uploads', 'reports')
            objects[(Bucket, Key)] = Body.read() if hasattr(Body, 'read') else Body
        elif operation == 'get_object':
            return {'Body': BytesIO(objects[(Bucket, Key)])}
        elif operation == 'delete_object':
            del objects[(Bucket, Key)]
        elif operation == 'list_objects_v2':
            assert Bucket in ('uploads', 'reports')
        else:
            raise AssertionError(operation)

    monkeypatch.setattr(artifacts, 'request', request)
    return TestClient(app), objects, tmp_path


def create_project(client, title):
    return client.post('/api/v1/projects', json={'title': title, 'topic': 'Sample topic',
        'description': 'Check private artifact handling.'}).raise_for_status().json()['id']


def test_upload_and_private_report_downloads(object_workspace, monkeypatch):
    client, objects, tmp_path = object_workspace
    project_id = create_project(client, 'Synthetic object test')
    other = create_project(client, 'Other project')
    base = '/api/v1/projects/' + project_id
    with pymupdf.open() as document:
        document.new_page().insert_text((72, 72), 'Synthetic evidence for a private object.')
        pdf = document.tobytes()
    uploaded = client.post(base + '/documents', files={'file': ('sample.pdf', pdf, 'application/pdf')})
    doc_id = uploaded.raise_for_status().json()['id']
    endpoint = f'/documents/{doc_id}/download'
    assert client.get(base + endpoint).content == pdf
    assert client.get('/api/v1/projects/' + other + endpoint).status_code == 404
    assert not (tmp_path / 'uploads').exists()
    assert any(bucket == 'uploads' for bucket, _ in objects)

    with artifacts.store_reports(pdf=pdf, docx=b'example-docx') as refs:
        job = automatic.start(project_id, automatic.ResearchOptions())
        monkeypatch.setenv('AI_PROVIDER', 'gemini')
        academic_job = academic.start(project_id, academic.AcademicConfig(consent=True))
        with repo.connection(write=True) as conn:
            conn.execute(automatic.jobs.update().where(automatic.jobs.c.id == job['id'])
                         .values(status='completed', pdf=refs['pdf']))
            conn.execute(academic.jobs.update().where(academic.jobs.c.id == academic_job['id'])
                         .values(status='completed', **refs))
    assert client.get(base + f"/research-jobs/{job['id']}/pdf").content == pdf
    assert client.get(base + f"/academic-jobs/{academic_job['id']}/exports/pdf").content == pdf
    assert client.get(base + f"/academic-jobs/{academic_job['id']}/exports/docx").content == b'example-docx'
    assert artifacts.read_report(pdf) == pdf


def test_partial_report_failure_cleans_private_objects(object_workspace):
    _, objects, _ = object_workspace
    with pytest.raises(RuntimeError, match='commit failed'):
        with artifacts.store_reports(pdf=b'test-pdf', docx=b'test-docx'):
            raise RuntimeError('commit failed')
    assert not objects

def test_s3_client_uses_path_style_and_checks_both_buckets(monkeypatch):
    from botocore.stub import Stubber

    monkeypatch.setenv('AWS_ENDPOINT_URL_S3', 'https://storage.example.org')
    monkeypatch.setenv('AWS_ACCESS_KEY_ID', 'synthetic-key')
    monkeypatch.setenv('AWS_SECRET_ACCESS_KEY', 'synthetic-secret')
    monkeypatch.setenv('AWS_REGION', 'us-east-2')
    artifacts.client.cache_clear()
    try:
        client = artifacts.client()
        assert client.meta.config.signature_version == 's3v4'
        assert client.meta.config.s3['addressing_style'] == 'path'
        with Stubber(client) as stub:
            for bucket in ('uploads', 'reports'):
                stub.add_response('list_objects_v2', {}, {'Bucket': bucket, 'MaxKeys': 1})
            artifacts.verify_buckets()
            stub.assert_no_pending_responses()
    finally:
        artifacts.client.cache_clear()
