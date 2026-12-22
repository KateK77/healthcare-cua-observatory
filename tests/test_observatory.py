import csv
import io
import json
from pathlib import Path
import pytest
from app import create_app
from storage import Store
from scripts.build_catalog import metrics

@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv('DATA_MODE', 'fixture')
    monkeypatch.delenv('RENDER', raising=False)
    app = create_app()
    app.config['TESTING'] = True
    return app.test_client()

def test_source_counts_and_unique_ids(client):
    # Freeze suite identities and sizes, but allow recorded outcomes to progress.
    expected = {'epic':288,'openevidence':473,'mychart':660,'pubmed':500,'waystar':395,'athenaone':472,'abridge':265,'pointclickcare':449,'zocdoc':369,'ada-health':319,'epic-rover':360}
    projects=client.get('/api/projects').json['projects']
    assert len(projects)==11
    assert sum(p['metrics']['total'] for p in projects)==4550
    for p in projects:
        m=p['metrics']; c=m['counts']
        assert m['total'] == expected[p['slug']]
        assert sum(c.values())==m['total']
        data=json.loads(client.get('/download/'+p['slug']+'.json').data)
        assert len(data['tests'])==m['total']
        assert len({t['id'] for t in data['tests']})==m['total']
        assert {s:sum(t['status']==s for t in data['tests']) for s in c}==c
        assert all(t['definition_source'] and t['result_source'] for t in data['tests'])
        assert client.get('/projects/'+p['slug']).status_code==200

def test_denominators_do_not_hide_blockers():
    result=metrics([{'status':s} for s in ['PASS','FAIL','BLOCKED','NOT_RUN','NOT_APPLICABLE']])
    assert result['suite_pass_rate']==20
    assert result['evaluated_pass_rate']==50
    assert result['coverage']==40
    assert metrics([{'status':'NOT_RUN'}])['suite_pass_rate'] is None
    assert metrics([{'status':'BLOCKED'}])['evaluated_pass_rate'] is None

def test_filters_pagination_and_detail(client):
    project=next(p for p in client.get('/api/projects').json['projects'] if p['slug']=='athenaone')
    passed=project['metrics']['counts']['PASS']
    first=client.get('/api/tests/athenaone?status=PASS&limit=100').json
    assert first['total']==passed and len(first['tests'])==min(100,passed)
    assert all(t['status']=='PASS' for t in first['tests'])
    last=client.get('/api/tests/athenaone?status=PASS&limit=100&page=999').json
    assert last['page']==max(1,(passed+99)//100)
    assert len(last['tests'])==(passed-100*(last['page']-1))
    data=client.get('/api/tests/epic-rover?q=CFR3-311').json
    assert data['total']==1
    assert client.get('/api/tests/epic-rover/CFR3-311').json['status']==data['tests'][0]['status']
    assert client.get('/api/tests/athenaone?q=%27%20OR%201%3D1--').json['total']==0
    easy=client.get('/api/tests/athenaone?difficulty=Easy&status=PASS').json
    assert all(t['difficulty']=='Easy' and t['status']=='PASS' for t in easy['tests'])
    assert client.get('/api/tests/athenaone?page=oops').status_code==400

def test_exports_and_missing_routes(client):
    response=client.get('/download/pointclickcare.csv')
    rows=list(csv.DictReader(io.StringIO(response.data.decode())))
    assert len(rows)==449
    assert sum(r['optional']=='True' for r in rows)==10
    exported=json.loads(client.get('/download/pointclickcare.json').data)['tests']
    assert {r['id']:r['status'] for r in rows}=={r['id']:r['status'] for r in exported}
    for route in ['/projects/nope','/api/tests/nope','/api/tests/epic/missing','/download/epic.exe']:
        assert client.get(route).status_code==404
    assert client.get('/').headers['X-Frame-Options']=='DENY'
    assert client.get('/healthz').json['status']=='ok'

def test_production_requires_database(monkeypatch):
    monkeypatch.delenv('DATABASE_URL', raising=False)
    monkeypatch.delenv('DATA_MODE', raising=False)
    with pytest.raises(RuntimeError): Store()
    monkeypatch.setenv('DATA_MODE','fixture')
    monkeypatch.setenv('RENDER','true')
    with pytest.raises(RuntimeError): Store()


def test_recovered_suites_and_original_outcomes(client):
    projects={p['slug']:p for p in client.get('/api/projects').json['projects']}
    for slug,counts in [('mychart',(485,32,143)),('pubmed',(331,23,146))]:
        p=projects[slug]
        assert tuple(p['metrics']['counts'][s] for s in ['PASS','FAIL','BLOCKED'])==counts
        assert p['metrics']['counts']['NOT_RUN']==0
    # The superseded100 suite remains a source archive, not part of the288 denominator.
    assert client.get('/api/tests/epic/CF-074').status_code==404
    cf=client.get('/api/tests/epic/CFE3-009').json
    assert cf['status']=='FAIL' and 'DEMO' in cf['reason']
    assert any('actual_actions' in h['record'] for h in cf['history'])
    mr=client.get('/api/tests/pubmed/MR3-091-1').json
    assert mr['status']=='PASS'
    assert any(h['status']=='BLOCKED' for h in mr['history'])
    assert any(h['status']=='PASS' for h in mr['history'])
    assert client.get('/projects/pubmed/tests/MR3-091-1').status_code==200
    af=client.get('/api/tests/athenaone/AF3-070').json
    assert af['criterion_results']
    assert af['original_definition'] and af['current_record']


def test_archive_security_and_preserved_bytes(client):
    import hashlib
    from evidence import archive_index
    meta=archive_index('mychart')
    example=next(e for e in meta['entries'] if e.get('sha256') and e['image'])
    response=client.get(example['url'])
    assert response.status_code==200
    assert hashlib.sha256(response.data).hexdigest()==example['sha256']
    assert response.mimetype in ['image/jpeg','image/png','image/webp']
    assert client.get('/source/mychart/'+'0'*64+'/fake.png').status_code==404
    assert client.get('/sources/mychart?q=progress_checkpoint').status_code==200
    assert client.get('/download/mychart/details.jsonl.gz').status_code==200
