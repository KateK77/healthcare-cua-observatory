import gzip
import hashlib
import json
from pathlib import Path
from evidence import archive_index
from storage import CATALOG


def test_every_case_has_matching_details_and_resolvable_local_sources():
    catalog=json.loads(gzip.decompress(CATALOG.read_bytes()))
    for project in catalog['projects']:
        slug=project['slug']
        raw=gzip.decompress((CATALOG.parent/'details'/f'{slug}.jsonl.gz').read_bytes())
        assert hashlib.sha256(raw).hexdigest()==project['detail_hash']
        details=[json.loads(line) for line in raw.splitlines()]
        summaries={t['id']:t for t in project['tests']}
        assert len(details)==len(summaries)==project['total']
        assert {t['id'] for t in details}==set(summaries)
        local_urls={e['url'] for e in archive_index(slug)['entries'] if e.get('sha256')}
        for detail in details:
            assert detail['status']==summaries[detail['id']]['status']
            assert detail['original_definition']
            if detail['status']!='NOT_RUN':
                assert detail['current_record'] and detail['history']
            for key in ('definition_source','result_source'):
                if detail[key].startswith('/source/'):
                    assert detail[key] in local_urls
            for history in detail['history']:
                assert history['record'] and history['sources']
                for source in history['sources']:
                    if source['url'].startswith('/source/'):
                        assert source['url'] in local_urls
            for image in detail['evidence']:
                if image['url'].startswith('/source/'):
                    assert image['url'] in local_urls


def test_supplemental_source_bytes_match_pinned_git_objects():
    for path in (CATALOG.parent/'supplemental').glob('*.json.gz'):
        import base64
        for entry in json.loads(gzip.decompress(path.read_bytes())):
            body=base64.b64decode(entry['content'])
            assert hashlib.sha1(b'blob '+str(len(body)).encode()+b'\0'+body).hexdigest()==entry['git_sha']


def test_actual_steps_and_acceptance_observations_are_exposed():
    rows=[json.loads(line) for line in gzip.open(CATALOG.parent/'details/abridge.jsonl.gz','rt')]
    case=next(r for r in rows if r['id']=='CB3-001')
    assert case['actual_actions']==case['current_record']['actual_steps']
    assert case['criterion_results']==case['current_record']['acceptance_observations']
    assert case['criterion_result_basis']=='Current source record'
