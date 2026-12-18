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
    expected = {'epic': (100,85,15,0), 'openevidence': (473,210,18,245), 'mychart':(100,0,0,0), 'pubmed':(100,0,0,0), 'waystar':(395,259,35,101), 'athenaone':(472,305,61,106), 'abridge':(265,153,43,69), 'pointclickcare':(449,0,0,0), 'zocdoc':(369,306,9,54), 'ada-health':(319,264,13,42), 'epic-rover':(360,220,39,99)}
    projects=client.get('/api/projects').json['projects']
    assert len(projects)==11
    assert sum(p['metrics']['total'] for p in projects)==3402
    for p in projects:
        m=p['metrics']; c=m['counts']
        assert (m['total'],c['PASS'],c['FAIL'],c['BLOCKED']) == expected[p['slug']]
        assert sum(c.values())==m['total']
        data=json.loads(client.get('/download/'+p['slug']+'.json').data)
        assert len(data['tests'])==m['total']
        assert len({t['id'] for t in data['tests']})==m['total']
        assert all(p['commit'] in t['definition_source'] for t in data['tests'])
        assert client.get('/projects/'+p['slug']).status_code==200

def test_denominators_do_not_hide_blockers():
    result=metrics([{'status':s} for s in ['PASS','FAIL','BLOCKED','NOT_RUN','NOT_APPLICABLE']])
    assert result['suite_pass_rate']==20
    assert result['evaluated_pass_rate']==50
    assert result['coverage']==40
    assert metrics([{'status':'NOT_RUN'}])['suite_pass_rate'] is None
    assert metrics([{'status':'BLOCKED'}])['evaluated_pass_rate'] is None

def test_filters_pagination_and_detail(client):
    first=client.get('/api/tests/athenaone?status=PASS&limit=100').json
    assert first['total']==305 and len(first['tests'])==100
    last=client.get('/api/tests/athenaone?status=PASS&limit=100&page=999').json
    assert last['page']==4 and len(last['tests'])==5
    data=client.get('/api/tests/epic-rover?q=CFR3-311').json
    assert data['total']==1
    assert client.get('/api/tests/epic-rover/CFR3-311').json['status']=='BLOCKED'
    assert client.get('/api/tests/athenaone?q=%27%20OR%201%3D1--').json['total']==0
    assert client.get('/api/tests/athenaone?difficulty=Easy&status=PASS').json['total']==25
    assert client.get('/api/tests/athenaone?page=oops').status_code==400

def test_exports_and_missing_routes(client):
    response=client.get('/download/pointclickcare.csv')
    rows=list(csv.DictReader(io.StringIO(response.data.decode())))
    assert len(rows)==449
    assert sum(r['optional']=='True' for r in rows)==10
    assert all(r['status']=='NOT_RUN' for r in rows)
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
