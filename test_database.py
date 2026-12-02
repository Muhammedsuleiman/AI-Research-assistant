import pytest
from sqlalchemy.exc import IntegrityError
from database import migrate_records,read_database
@pytest.fixture
def sample_data():
    return ([{'id':'p1','title':'Research','topic':'AI','description':'Migration','status':'Active','created_at':'2026-11-28T00:00:00+00:00'}],[{'id':'d1','project_id':'p1','file_name':'sample.pdf','file_hash':'hash','stored_path':'uploads/d1.pdf','file_size':123,'title':'Research','author':'Unknown','page_count':1,'pages':[{'page_number':1,'text':'AI research'}],'uploaded_at':'2026-11-28T00:00:00+00:00'}])
def test_migration(tmp_path,sample_data):
    p,d=sample_data; path=tmp_path/'test.db'; assert migrate_records(p,d,path)=={'projects':1,'documents':1}; assert read_database(path)=={'projects':p,'documents':d}
def test_repeat_migration(tmp_path,sample_data):
    p,d=sample_data; path=tmp_path/'test.db'; migrate_records(p,d,path); migrate_records(p,d,path); assert read_database(path)=={'projects':p,'documents':d}
def test_protect_existing_data(tmp_path,sample_data):
    p,d=sample_data; path=tmp_path/'test.db'; migrate_records(p,d,path)
    with pytest.raises(ValueError): migrate_records([{**p[0],'title':'Changed'}],d,path)
    assert read_database(path)=={'projects':p,'documents':d}
def test_missing_project(tmp_path,sample_data):
    _,d=sample_data; path=tmp_path/'test.db'
    with pytest.raises(ValueError): migrate_records([],d,path)
    assert not path.exists()
def test_transaction_rollback(tmp_path,sample_data):
    p,d=sample_data; path=tmp_path/'test.db'
    with pytest.raises(IntegrityError): migrate_records(p,d+[{**d[0],'id':'d2'}],path)
    assert read_database(path)=={'projects':[],'documents':[]}
