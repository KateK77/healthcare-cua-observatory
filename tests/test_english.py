import gzip
import hashlib
import json

import pytest

from app import create_app
from english import HAN, english
from storage import CATALOG


def assert_preserved(before, after):
    """Translation must retain every field, list item and non-translated value."""
    if isinstance(before, dict):
        assert len(before) == len(after)
        for key, value in before.items():
            assert_preserved(value, after[english(key)])
    elif isinstance(before, list):
        assert len(before) == len(after)
        for old, new in zip(before, after):
            assert_preserved(old, new)
    elif not isinstance(before, str) or not HAN.search(before):
        assert before == after
    else:
        assert isinstance(after, str) and after.strip() and not HAN.search(after)


def test_all_records_are_english_without_losing_history_or_evidence():
    catalog = json.loads(gzip.decompress(CATALOG.read_bytes()))
    manifest = json.loads((CATALOG.parent/'english/manifest.json').read_text())
    total = 0
    for project in catalog['projects']:
        slug = project['slug']
        originals = [json.loads(line) for line in gzip.open(CATALOG.parent/f'details/{slug}.jsonl.gz', 'rt')]
        raw = gzip.decompress((CATALOG.parent/f'english/details/{slug}.jsonl.gz').read_bytes())
        translated = [json.loads(line) for line in raw.splitlines()]
        assert len(originals) == len(translated) == project['total']
        assert manifest['projects'][slug]['sha256'] == hashlib.sha256(raw).hexdigest()
        assert not HAN.search(raw.decode())
        for before, after in zip(originals, translated):
            assert_preserved(before, after)
            assert before['id'] == after['id']
            assert before['status'] == after['status']
            assert before['evidence'] == after['evidence']
            assert len(before['history']) == len(after['history'])
        assert_preserved(project, english(project))
        total += len(translated)
    assert total == 4362


def test_english_search_details_and_exports(monkeypatch):
    monkeypatch.setenv('DATA_MODE', 'fixture')
    monkeypatch.delenv('RENDER', raising=False)
    client = create_app().test_client()
    case = client.get('/api/tests/epic-rover/CFR3-001').json
    assert case['title'] == 'Six-role demo card descriptions'
    assert case['module'] == '01 Login and identity'
    result = client.get('/api/tests/epic-rover?q=Nurse%20login').json
    assert 'CFR3-003' in {row['id'] for row in result['tests']}
    for slug in ['epic-rover', 'pubmed', 'athenaone', 'openevidence']:
        for extension in ['json', 'csv']:
            response = client.get(f'/download/{slug}.{extension}')
            assert response.status_code == 200
            assert not HAN.search(response.data.decode())
        response = client.get(f'/download/{slug}/details.jsonl.gz')
        assert response.status_code == 200
        assert not HAN.search(gzip.decompress(response.data).decode())
    assert not HAN.search(client.get('/projects/epic-rover/tests/CFR3-001').data.decode())


def test_unreviewed_text_is_not_silently_published():
    with pytest.raises(ValueError, match='Untranslated evaluation text'):
        english('\u672a\u7ffb\u8bd1\u7684\u65b0\u6d4b\u8bd5')
