"""Reviewed English editions of immutable evaluation records.

Original database rows, source archives and evidence bytes remain untouched.
The dictionary uses hashes so its published content is English-only.
"""
import hashlib
import json
import re
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).parent
HAN = re.compile(r'[\u3400-\u9fff]')
LANGUAGE_REVISION = 'en-2026-12-18-r1'
TRANSLATED_PROJECTS = {'epic-rover', 'pubmed', 'athenaone', 'openevidence', 'mychart', 'ada-health', 'abridge', 'waystar'}

@lru_cache(maxsize=1)
def dictionary():
    return json.loads((ROOT/'data/english/strings.json').read_text(encoding='utf-8'))

def english(value):
    if isinstance(value, str):
        if not HAN.search(value):
            return value
        key = hashlib.sha256(value.encode('utf-8')).hexdigest()
        if key not in dictionary():
            raise ValueError(f'Untranslated evaluation text: {key}')
        return dictionary()[key]
    if isinstance(value, list):
        return [english(item) for item in value]
    if isinstance(value, dict):
        return {english(key): english(item) for key, item in value.items()}
    return value

class EnglishStore:
    """Presentation adapter: no database writes or outcome changes."""
    def __init__(self, source):
        self.source = source
        self.catalog = source.catalog
        self.snapshot_id = source.snapshot_id

    def projects(self):
        projects = english(self.source.projects())
        for project in projects:
            project['language'] = 'en'
            if project['slug'] in TRANSLATED_PROJECTS:
                project['english_source_url'] = project['repository_url'] + '/tree/main/docs/evaluation/english'
        return projects

    def cases(self, slug):
        return english(self.source.cases(slug))

    def detail(self, slug, test_id):
        return english(self.source.detail(slug, test_id))

    def status(self):
        return {**self.source.status(), 'language': 'en', 'language_revision': LANGUAGE_REVISION}
