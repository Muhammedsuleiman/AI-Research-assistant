"""Shared database schema and safe legacy SQLite import."""
from functools import lru_cache
from pathlib import Path
import os
from sqlalchemy import JSON, Column, ForeignKey, Integer, MetaData, String, Table, Text, UniqueConstraint, create_engine, event, select
from sqlalchemy.engine import URL, make_url
from dotenv import load_dotenv
BASE_DIR=Path(__file__).resolve().parent
load_dotenv(BASE_DIR / '.env.local', override=False)
load_dotenv(BASE_DIR / '.env', override=False)
DATA_DIR=Path(os.getenv('RESEARCH_DATA_DIR',str(BASE_DIR))).resolve()
DB_FILE=DATA_DIR/'research.db'
metadata=MetaData()
projects_table=Table('projects',metadata,Column('id',String,primary_key=True),*[Column(k,Text,nullable=False) for k in ('title','topic','description','status','created_at')])
documents_table=Table('documents',metadata,Column('id',String,primary_key=True),Column('project_id',String,ForeignKey('projects.id',ondelete='RESTRICT'),nullable=False),*[Column(k,Text,nullable=False) for k in ('file_name','file_hash','stored_path','title','author','uploaded_at')],Column('file_size',Integer,nullable=False),Column('page_count',Integer,nullable=False),Column('pages',JSON,nullable=False),UniqueConstraint('project_id','file_hash'))

def create_db_engine(db_path=DB_FILE):
    engine=create_engine(URL.create('sqlite',database=str(Path(db_path).resolve())),connect_args={'timeout':30}, hide_parameters=True)
    @event.listens_for(engine,'connect')
    def foreign_keys(conn,_):
        cursor=conn.cursor()
        try: cursor.execute('PRAGMA foreign_keys=ON')
        finally: cursor.close()
    return engine

def backend():
    selected = os.getenv('RESEARCH_DB_BACKEND', 'sqlite').lower()
    if selected not in ('sqlite', 'postgresql'):
        raise RuntimeError('RESEARCH_DB_BACKEND must be sqlite or postgresql.')
    return selected


def postgres_url(*, direct=False):
    from sqlalchemy.exc import ArgumentError

    value = (os.getenv('DATABASE_URL_UNPOOLED', '').strip() if direct else '')
    value = value or os.getenv('DATABASE_URL', '').strip()
    try:
        url = make_url(value)
    except ArgumentError:
        raise RuntimeError('Set DATABASE_URL to a valid PostgreSQL connection URL.') from None
    if url.drivername not in ('postgres', 'postgresql', 'postgresql+psycopg') or not url.host:
        raise RuntimeError('Set DATABASE_URL to a valid PostgreSQL connection URL.')
    if direct and '-pooler.' in url.host:
        raise RuntimeError('Set DATABASE_URL_UNPOOLED to the direct Neon URL for schema initialization.')
    mode = url.query.get('sslmode', 'require')
    if url.host not in ('localhost', '127.0.0.1', '::1') and mode not in ('require', 'verify-ca', 'verify-full'):
        raise RuntimeError('Remote PostgreSQL requires TLS.')
    return url.set(drivername='postgresql+psycopg').update_query_dict({'sslmode': mode})


@lru_cache(maxsize=2)
def postgres_engine(*, direct=False):
    return create_engine(postgres_url(direct=direct), hide_parameters=True, pool_pre_ping=True,
                         pool_size=3, max_overflow=2,
                         connect_args={'connect_timeout': 10, 'prepare_threshold': None})


def lock_writes(connection):
    if connection.dialect.name == 'postgresql':
        # Preserve the serialized job claims and duplicate checks used by SQLite.
        connection.exec_driver_sql('SELECT pg_advisory_xact_lock(1297437266)')
    else:
        connection.exec_driver_sql('BEGIN IMMEDIATE')


def upsert(connection, table):
    if connection.dialect.name == 'postgresql':
        from sqlalchemy.dialects.postgresql import insert
    else:
        from sqlalchemy.dialects.sqlite import insert
    return insert(table)


def read_rows(connection,table): return [dict(row) for row in connection.execute(select(table)).mappings()]

def index_records(records,table):
    result={}
    for r in records:
        if set(r)!=set(table.columns.keys()) or r['id'] in result: raise ValueError(f'Invalid or duplicate record in {table.name}.')
        result[r['id']]=r
    return result

def migrate_records(projects,documents,db_path=DB_FILE):
    p=index_records(projects,projects_table); d=index_records(documents,documents_table)
    if any(r['project_id'] not in p for r in documents): raise ValueError('A document refers to a missing project.')
    engine=create_db_engine(db_path)
    try:
        metadata.create_all(engine)
        with engine.begin() as conn:
            old_p=read_rows(conn,projects_table); old_d=read_rows(conn,documents_table)
            if old_p or old_d:
                if index_records(old_p,projects_table)!=p or index_records(old_d,documents_table)!=d: raise ValueError('Database contains different data. Migration stopped.')
            else:
                if projects: conn.execute(projects_table.insert(),projects)
                if documents: conn.execute(documents_table.insert(),documents)
        return {'projects':len(projects),'documents':len(documents)}
    finally: engine.dispose()

def read_database(db_path=DB_FILE):
    if not Path(db_path).is_file(): raise FileNotFoundError('Database has not been created.')
    engine=create_db_engine(db_path)
    try:
        with engine.connect() as conn: return {'projects':read_rows(conn,projects_table),'documents':read_rows(conn,documents_table)}
    finally: engine.dispose()

def main():
    from storage import load_projects
    from document_manager import load_documents
    p,d=load_projects(),load_documents()
    result=migrate_records(p,d)
    current=read_database()
    assert index_records(current['projects'],projects_table)==index_records(p,projects_table)
    assert index_records(current['documents'],documents_table)==index_records(d,documents_table)
    print('DATABASE MIGRATION VERIFIED',result,'\nOriginal JSON files have not been modified.')

if __name__=='__main__': main()
