import gzip
import hashlib
import json
import zipfile

from app import create_app
from evidence import Parts, archive_index
from storage import CATALOG


def test_carepoint_latest_recovery_and_historical_gaps(monkeypatch):
    monkeypatch.setenv('DATA_MODE', 'fixture')
    monkeypatch.delenv('RENDER', raising=False)
    client = create_app().test_client()
    project = next(p for p in client.get('/api/projects').json['projects'] if p['slug'] == 'pointclickcare')
    assert project['commit'] == '35b1a065215ccd53a414b2113a6b8e7230b66eac'
    assert {s: project['metrics']['counts'][s] for s in ('PASS', 'FAIL', 'BLOCKED', 'NOT_RUN')} == {
        'PASS': 386, 'FAIL': 22, 'BLOCKED': 21, 'NOT_RUN': 20
    }
    for tid in ('CP3-180', 'CP3-309'):
        case = client.get('/api/tests/pointclickcare/' + tid).json
        assert case['status'] == 'PASS'
        assert case['criterion_results'] == case['current_record']['acceptance_checks']
        assert {'PASS', 'BLOCKED'} <= {h['status'] for h in case['history']}
        image = next(e for e in case['evidence'] if 'recovery-20261220' in e['path'])
        response = client.get(image['url'])
        assert response.status_code == 200
        assert hashlib.sha256(response.data).hexdigest() == image['sha256']
    for number in range(191, 211):
        case = client.get(f'/api/tests/pointclickcare/CP3-{number}').json
        assert case['status'] == 'NOT_RUN'
        assert case['current_record']['execution_state'] == 'ARCHIVAL_GAP'
        assert 'ARCHIVAL GAP' in case['reason']
    assert client.get('/projects/pointclickcare/tests/CP3-309').status_code == 200


def test_carepoint_mirrored_evidence_bytes_match_git_objects():
    meta = archive_index('pointclickcare')
    images = [e for e in meta['entries'] if e['image']]
    assert len({e['git_sha'] for e in images}) == 2377
    assert all(e.get('sha256') and not e.get('private') for e in images)
    with Parts('pointclickcare') as stream, zipfile.ZipFile(stream) as archive:
        for entry in {e['sha256']: e for e in images}.values():
            body = archive.read(entry['sha256'])
            assert hashlib.sha256(body).hexdigest() == entry['sha256']
            assert hashlib.sha1(b'blob ' + str(len(body)).encode() + b'\0' + body).hexdigest() == entry['git_sha']


def test_carepoint_acceptance_fields_and_prior_sources_are_preserved():
    rows = [json.loads(line) for line in gzip.open(CATALOG.parent / 'details/pointclickcare.jsonl.gz', 'rt')]
    for row in rows:
        if row['current_record'].get('acceptance_checks'):
            assert row['criterion_results'] == row['current_record']['acceptance_checks']
    assert any(e['origin'].startswith('Recovered original archive: previous-import-')
               for e in archive_index('pointclickcare')['entries'])
