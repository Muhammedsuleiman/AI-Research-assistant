from models import ResearchProject
p=ResearchProject('Title','Topic','Description')
assert p.title=='Title' and p.status=='Active'; print('Test 1: Project creation - PASSED')
assert len(p.to_dict())==6; print('Test 2: Dictionary conversion - PASSED')
assert ResearchProject.from_dict(p.to_dict()).to_dict()==p.to_dict(); print('Test 3: Object reconstruction - PASSED')
assert ResearchProject('A','B','C').id!=p.id; print('Test 4: Unique identifiers - PASSED')
try: ResearchProject(' ','B','C')
except ValueError: pass
else: raise AssertionError('Invalid project accepted')
print('Test 5: Input validation - PASSED\nAll 5 model tests passed!')
