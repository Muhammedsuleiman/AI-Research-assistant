"""Offline end-to-end tests for retrieval, history, agent, dashboard and exports."""
import pytest
import pymupdf
from fastapi.testclient import TestClient
from database import migrate_records
from api import app
import sqlite_repository as repo
import research_service as r
import llm_service

client=TestClient(app)
@pytest.fixture
def project(tmp_path,monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "gemini")
    db=tmp_path/'research.db';migrate_records([],[],db)
    monkeypatch.setattr(repo,'DB_FILE',db);monkeypatch.setattr(repo,'BASE_DIR',tmp_path);monkeypatch.setattr(repo,'UPLOAD_DIR',tmp_path/'uploads')
    monkeypatch.setenv('APP_PASSWORD','');monkeypatch.setenv('REQUIRE_AUTH','0')
    p=repo.create_project('Research','Solar energy','Research test'); q=repo.create_project('Private','Other','Isolation')
    for owner,text,name in [(p,'Solar panels convert sunlight into electricity.','solar.pdf'),(q,'Confidential unrelated evidence.','private.pdf')]:
        path=tmp_path/name
        with pymupdf.open() as pdf: pdf.new_page().insert_text((72,72),text);pdf.save(str(path))
        repo.upload_document(owner['id'],path)
    return p

def url(p,suffix): return '/api/v1/projects/'+p['id']+suffix

def test_dashboard():
    res=client.get('/dashboard');assert res.status_code==200 and 'Research Assistant' in res.text
    assert client.get('/assets/app.js').status_code==200

def test_keyword_question(project,monkeypatch):
    def generate(prompt,data,**kwargs):
        assert 'untrusted' in prompt and len(data['sources'])==1
        assert 'Confidential' not in str(data);return 'Solar panels convert sunlight [S1].'
    monkeypatch.setattr(r,'generate',generate)
    result=client.post(url(project,'/ask'),json={'question':'solar panels','mode':'keyword'})
    assert result.status_code==200,result.text
    assert result.json()['sources'][0]['page_number']==1 and result.json()['cited_sources']==['S1']
    assert client.get(url(project,'/history')).json()['history'][0]['id']==result.json()['history_id']

def test_no_keyword_match(project,monkeypatch):
    monkeypatch.setattr(r,'generate',lambda *a:pytest.fail('No provider request expected'))
    result=client.post(url(project,'/ask'),json={'question':'astronomy','mode':'keyword'})
    assert result.status_code==200 and result.json()['sources']==[]

def test_vector_index_cache(project,monkeypatch):
    calls=[]
    def embed(texts,model): calls.append(texts);return [[1.,0.] for _ in texts]
    monkeypatch.setattr(r,'embed',embed)
    assert client.post(url(project,'/index')).json()['new_embeddings']==1
    assert client.post(url(project,'/index')).json()['new_embeddings']==0
    assert len(calls)==1
    monkeypatch.setattr(r,'generate',lambda *args:'Answer [S1].')
    assert client.post(url(project,'/ask'),json={'question':'solar energy'}).status_code==200
    assert len(calls)==2

def test_unknown_citation(project,monkeypatch):
    monkeypatch.setattr(r,'generate',lambda *args:'Unsupported [S9].')
    assert client.post(url(project,'/ask'),json={'question':'solar','mode':'keyword'}).status_code==502
    assert r.history(project['id'])==[]

def test_agent(project,monkeypatch):
    monkeypatch.setattr(r,'generate',lambda prompt,data,**kwargs:'solar efficiency\nsolar research\nignored third' if 'two short' in prompt else 'Academic findings [S1].')
    queries=[]
    def search(q): queries.append(q);return [{'title':'Paper','url':'https://doi.org/example','excerpt':'Solar research','type':'academic'}]
    monkeypatch.setattr(r,'openalex_search',search)
    response=client.post(url(project,'/research'),json={'question':'solar','agent':True})
    assert response.status_code==200,response.text
    assert len(queries)==2 and len(response.json()['sources'])==1
    assert r.history(project['id'])[0]['kind']=='agent'

def test_summary_saved(project,monkeypatch):
    d=repo.get_project_documents(project['id'])[0]
    monkeypatch.setattr(llm_service,'summarize_document',lambda doc,style:{'summary':'Summary','source_pages':[1]})
    response=client.post(url(project,'/documents/'+d['id']+'/summary'),json={})
    assert response.status_code==200 and r.history(project['id'])[0]['kind']=='summary'

def test_pdf_report(project):
    r.save_history(project['id'],'question','Solar question',{'answer':'Answer with evidence','sources':[{'label':'S1','file_name':'solar.pdf','page_number':1}]})
    res=client.get(url(project,'/report'));assert res.status_code==200 and res.content.startswith(b'%PDF')
    with pymupdf.open(stream=res.content,filetype='pdf') as pdf: assert 'Answer with evidence' in ''.join(p.get_text() for p in pdf)

def test_auth(monkeypatch):
    monkeypatch.setenv('APP_PASSWORD','test-secret');monkeypatch.setenv('APP_USERNAME','researcher')
    assert client.get('/').status_code==401
    assert client.get('/',auth=('researcher','test-secret')).status_code==200

def test_invalid_and_missing(project):
    assert client.post(url(project,'/ask'),json={'question':' '}).status_code==422
    assert client.get('/api/v1/projects/no-such/history').status_code==404

def test_cross_origin_write(project):
    assert client.post(url(project,'/ask'),headers={'Origin':'https://untrusted.example'},json={'question':'solar'}).status_code==403
