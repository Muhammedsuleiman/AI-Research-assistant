"""Offline Gemini request/response and provider isolation tests."""
from unittest.mock import MagicMock
import httpx
import pytest
import llm_service as llm
import research_service as research

@pytest.fixture(autouse=True)
def config(monkeypatch):
    monkeypatch.setenv('AI_PROVIDER', 'gemini')
    monkeypatch.setenv('GEMINI_API_KEY', 'gemini-test-secret')
    monkeypatch.setenv('GEMINI_MODEL', 'gemini-3.8-flash')
    monkeypatch.setenv('GEMINI_EMBEDDING_MODEL', 'gemini-embedding-001')
    monkeypatch.setenv('OPENAI_API_KEY', 'openai-test-secret')
    post = MagicMock()
    monkeypatch.setattr(llm.httpx, 'post', post)
    return post


def test_status():
    assert llm.ai_status() == {'provider':'gemini','model':'gemini-3.8-flash','configured':True}


def test_summary(config):
    config.return_value = httpx.Response(200, json={'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':'hidden','thought':True},{'text':'Finding [p. 1]'}]}}]})
    result = llm.summarize_document({'id':'d','project_id':'p','file_name':'a.pdf','pages':[{'page_number':1,'text':'Finding'}]})
    assert result['summary']=='Finding [p. 1]' and result['provider']=='gemini'
    args, kwargs = config.call_args
    assert args[0].endswith('/gemini-3.8-flash:generateContent')
    assert kwargs['headers'] == {'x-goog-api-key':'gemini-test-secret'}
    assert 'untrusted' in kwargs['json']['systemInstruction']['parts'][0]['text']
    assert 'Finding' in kwargs['json']['contents'][0]['parts'][0]['text']


def test_research_generation(config):
    config.return_value = httpx.Response(200,json={'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':'Answer [S1]'}]}}]})
    assert research.generate('Use sources',{'sources':['test']})=='Answer [S1]'
    assert config.call_args.args[0].endswith(':generateContent')


def test_embeddings(config):
    config.return_value = httpx.Response(200,json={'embeddings':[{'values':[1.0]*768},{'values':[2.0]*768}]})
    vectors = research.embed(['a','b'],'gemini-embedding-001')
    assert vectors[1][0]==2 and len(vectors[0])==768
    args, kwargs = config.call_args
    assert args[0].endswith('/gemini-embedding-001:batchEmbedContents')
    assert len(kwargs['json']['requests'])==2
    assert kwargs['json']['requests'][0]['outputDimensionality']==768


def test_bad_embeddings(config):
    config.return_value = httpx.Response(200,json={'embeddings':[{'values':[1.0]}]})
    with pytest.raises(llm.AIServiceError) as err:
        research.embed(['a'],'gemini-embedding-001')
    assert err.value.status_code==502


def test_missing_key_no_fallback(config,monkeypatch):
    monkeypatch.setenv('GEMINI_API_KEY','')
    assert not llm.ai_status()['configured']
    with pytest.raises(llm.AIServiceError) as err:
        llm.generate_text('instruction','source')
    assert err.value.status_code==503
    config.assert_not_called()


def test_quota(config):
    config.return_value = httpx.Response(429,json={})
    with pytest.raises(llm.AIServiceError) as err:
        llm.generate_text('instruction','source')
    assert err.value.status_code==429


def test_incomplete(config):
    config.return_value = httpx.Response(200,json={'candidates':[{'finishReason':'MAX_TOKENS','content':{'parts':[{'text':'partial'}]}}]})
    with pytest.raises(llm.AIServiceError) as err:
        llm.generate_text('instruction','source')
    assert err.value.status_code==502


def test_openai_selection(config,monkeypatch):
    monkeypatch.setenv('AI_PROVIDER','openai')
    monkeypatch.setenv('OPENAI_MODEL','test-model')
    config.return_value = httpx.Response(200,json={'status':'completed','output':[{'type':'message','role':'assistant','content':[{'type':'output_text','text':'Answer'}]}]})
    assert llm.generate_text('instruction','source')=='Answer'
    assert config.call_args.args[0]=='https://api.openai.com/v1/responses'
    assert config.call_args.kwargs['headers']=={'Authorization':'Bearer openai-test-secret'}

def test_transient_overload_uses_explicit_same_provider_fallback(config, monkeypatch):
    monkeypatch.setenv('GEMINI_FALLBACK_MODEL', 'configured-fallback')
    monkeypatch.setattr(llm.time, 'sleep', lambda _: None)
    config.side_effect = [
        *[httpx.Response(503)] * 3,
        httpx.Response(200, json={'candidates': [{'finishReason': 'STOP',
            'content': {'parts': [{'text': 'Fallback answer'}]}}]}),
    ]
    assert llm.generate_text('instruction', 'source') == 'Fallback answer'
    assert config.call_count == 4
    assert all('generativelanguage.googleapis.com' in call.args[0] for call in config.call_args_list)
    assert config.call_args.args[0].endswith('/configured-fallback:generateContent')


def test_long_retry_after_fails_without_sleep(config, monkeypatch):
    sleeper = MagicMock()
    monkeypatch.setattr(llm.time, 'sleep', sleeper)
    config.return_value = httpx.Response(429, headers={'Retry-After': '120'})
    with pytest.raises(llm.AIServiceError) as error:
        llm.generate_text('instruction', 'source')
    assert error.value.status_code == 429
    assert config.call_count == 1
    sleeper.assert_not_called()
