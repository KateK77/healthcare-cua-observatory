import gzip
import hashlib
import json
import zipfile

from app import create_app
from evidence import Parts, archive_index
from storage import CATALOG

RUN = 'docs/testing/cua288-v3/runs/cfe3-20261221-local-a/'
COMMIT = '0f5b50a84afee7024f1604143fb85a4ec267cd4f'


def test_frozen_288_results_and_full_presentation(monkeypatch):
    monkeypatch.setenv('DATA_MODE', 'fixture')
    monkeypatch.delenv('RENDER', raising=False)
    client = create_app().test_client()
    project = next(p for p in client.get('/api/projects').json['projects'] if p['slug'] == 'epic')
    assert project['commit'] == COMMIT
    assert project['source_hashes']['definition_path'] == 'fd130d558f151cf2191385a0501257d654cc5574eb79abfee8a51192bee95a7e'
    assert {s: project['metrics']['counts'][s] for s in ('PASS', 'FAIL', 'BLOCKED', 'NOT_RUN')} == {'PASS': 245, 'FAIL': 13, 'BLOCKED': 30, 'NOT_RUN': 0}
    rows = [json.loads(line) for line in gzip.open(CATALOG.parent/'details/epic.jsonl.gz', 'rt')]
    assert {r['id'] for r in rows} == {f'CFE3-{n:03d}' for n in range(1, 289)}
    entries = {e['path']: e for e in archive_index('epic')['entries']}
    for row in rows:
        assert row['observed'] and row['actual_actions'] and row['history']
        assert row['criterion_results'] == row['current_record']['criteria']
        assert {c['criterion_id'] for c in row['criterion_results']} == {c['id'] for c in row['original_definition']['acceptance_criteria']}
        if row['status'] in ('FAIL', 'BLOCKED'):
            assert row['reason']
        included = {e['sha256'] for e in row['evidence']}
        for criterion in row['criterion_results']:
            for ref in criterion.get('evidence_paths', []):
                if ref.endswith('.jpg'):
                    assert entries[RUN+ref]['sha256'] in included
    for tid in ('CFE3-008', 'CFE3-009', 'CFE3-167', 'CFE3-287', 'CFE3-288'):
        assert client.get('/projects/epic/tests/'+tid).status_code == 200
    blocked = client.get('/api/tests/epic/CFE3-288').json
    assert blocked['status'] == 'BLOCKED' and 'mixed-case' in blocked['reason']
    assert client.get('/api/tests/epic?status=BLOCKED').json['total'] == 30
    image = client.get('/api/tests/epic/CFE3-287').json['evidence'][0]
    response = client.get(image['url'])
    assert response.status_code == 200 and response.mimetype == 'image/jpeg'
    assert hashlib.sha256(response.data).hexdigest() == image['sha256']


def test_careflow_screenshot_integrity_and_legacy_suite_preservation():
    entries = archive_index('epic')['entries']
    images = [e for e in entries if e['image'] and e['path'].startswith('docs/testing/cua288-v3/')]
    assert len(images) == 1580
    assert all(e.get('sha256') and not e.get('private') for e in images)
    assert not any('.private/' in e['path'] or e['name'] == 'credentials.json' or e['name'].endswith('.sqlite3') for e in entries)
    previous = [e for e in entries if e['origin'].startswith('Recovered original archive: previous-import-')]
    assert len(previous) == 105
    with Parts('epic') as stream, zipfile.ZipFile(stream) as archive:
        for entry in {e['sha256']: e for e in images+previous}.values():
            body = archive.read(entry['sha256'])
            assert hashlib.sha256(body).hexdigest() == entry['sha256']
            assert hashlib.sha1(b'blob '+str(len(body)).encode()+b'\0'+body).hexdigest() == entry['git_sha']
        definition = next(e for e in previous if e['path'].endswith('/tasks.json'))
        original = json.loads(archive.read(definition['sha256']))
        assert len(original if isinstance(original, list) else original['tasks']) == 100


def test_other_ten_project_catalogs_unchanged():
    expected = {
        'openevidence': 'dc8ee1dd2024f3e8707d77b49210238575b97f6121a847e56bcddfdb57f35108',
        'mychart': '8c1abf7cd781058dc49a7a824de06dffb17f7eff40949750968842f8254a1f01',
        'pubmed': '2ae0e85b8310302edbe913587545e654276ff85c76996c0d9c99365dab1030ea',
        'waystar': '24243e1eedefd376e027ad8d76fde991534ab2b8150aa4de95d4d1dac13c0abf',
        'athenaone': 'db31543c614e36dc7614c510e0aa7df47edba44b4440d90dfa1825f0663d4d67',
        'abridge': '41725daa4494c90f9bc823b4e267f520857dc05454d33c4bf936c78d4d527410',
        'pointclickcare': 'cfb940e1451fa4b36ed195be5ac6f286316c47dd36a2a19852c3d1dc2e397bf6',
        'zocdoc': '87a386d126084a4ef9f24f4629bf75581262109b934756736d3a77db084dae1d',
        'ada-health': '110b19a654eead424dbaa56cd259c15d9c13569cff9728f7de7baa2976a3af48',
        'epic-rover': 'f702e8d09b9909ffbc66682e72e3990cd7a450becf5cd97ac7b39242070431aa',
    }
    catalog = json.loads(gzip.decompress(CATALOG.read_bytes()))
    for project in catalog['projects']:
        if project['slug'] in expected:
            assert hashlib.sha256(json.dumps(project, sort_keys=True, ensure_ascii=False).encode()).hexdigest() == expected[project['slug']]
