"""Legacy JSON storage, retained for migration and tests only."""
import json
from pathlib import Path
DATA_FILE=Path(__file__).resolve().parent/'projects.json'

def validate_projects(projects):
    if not isinstance(projects,list): raise ValueError('Invalid project list.')
    for p in projects:
        if not isinstance(p,dict) or not all(isinstance(p.get(k),str) for k in ('id','title','topic','description','status','created_at')):
            raise ValueError('Invalid project record.')

def load_projects():
    try: data=json.loads(DATA_FILE.read_text(encoding='utf-8'))
    except FileNotFoundError: return []
    validate_projects(data)
    return data

def save_projects(projects):
    validate_projects(projects)
    temp=DATA_FILE.with_suffix('.tmp')
    temp.write_text(json.dumps(projects,indent=4,ensure_ascii=False),encoding='utf-8')
    temp.replace(DATA_FILE)
