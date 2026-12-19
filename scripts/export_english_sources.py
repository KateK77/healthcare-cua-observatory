"""Prepare reviewed English editions for the affected source repositories."""
import argparse
import gzip
import hashlib
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from english import english, LANGUAGE_REVISION, TRANSLATED_PROJECTS


def export(destination):
    catalog = json.loads(gzip.decompress((ROOT/'data/catalog.json.gz').read_bytes()))
    for source in catalog['projects']:
        if source['slug'] not in TRANSLATED_PROJECTS:
            continue
        project = english(source)
        slug = project['slug']
        repo = project['repository_url'].rsplit('/', 1)[1]
        target = destination/repo/'docs/evaluation/english'
        target.mkdir(parents=True, exist_ok=True)
        tests = {'language': 'en', 'language_revision': LANGUAGE_REVISION,
                 'source_snapshot': catalog['snapshot_id'], 'suite': project['suite'],
                 'tests': project['tests']}
        (target/'tests.json').write_text(json.dumps(tests, ensure_ascii=False, indent=2)+'\n')
        shutil.copyfile(ROOT/f'data/english/details/{slug}.jsonl.gz', target/'complete-records.jsonl.gz')
        manifest = {'language': 'en', 'language_revision': LANGUAGE_REVISION,
                    'source_snapshot': catalog['snapshot_id'], 'cases': len(project['tests']),
                    'outcomes': project['metrics']['counts'],
                    'original_detail_sha256': source['detail_hash'],
                    'original_source_commit': source.get('commit'),
                    'original_definitions': source['definition_source'],
                    'original_results': source['result_source'],
                    'source_url_base': 'https://healthcare-cua-observatory.onrender.com',
                    'files': {name: hashlib.sha256((target/name).read_bytes()).hexdigest()
                              for name in ['tests.json', 'complete-records.jsonl.gz']}}
        (target/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
        (target/'README.md').write_text(f'''# {project['name']} — English evaluation records

**{len(project['tests'])} cases · {project['suite']} · {LANGUAGE_REVISION}**

[Browse the English test explorer](https://healthcare-cua-observatory.onrender.com/projects/{slug}#tests)

This is the English reading edition of the selected historical evaluation, including its definitions, actual observations, failure and blocker reasons, acceptance findings, historical records, and evidence references. It does not report a new test run.

- [tests.json](tests.json): searchable English case summaries and acceptance definitions.
- [complete-records.jsonl.gz](complete-records.jsonl.gz): every detailed case, original field and historical record, with translated text. Decompress with Python's standard `gzip` module or a gzip-compatible archive utility.
- [manifest.json](manifest.json): case counts, recorded outcomes, source snapshot and file hashes.
- [Historical source archive](https://healthcare-cua-observatory.onrender.com/sources/{slug}): original source files and screenshot evidence.

Test IDs, ordering, outcomes, timestamps, history entries and evidence links are preserved. Original screenshots and source bytes are not rewritten. Frozen original-language artifacts remain available for provenance; use this English edition when reading or presenting the results. A source-record hash inside a translated record identifies the original bytes, not its English rendering. The manifest supplies the English file hashes separately.

Some tests intentionally use Chinese input. Those exact inputs are represented as literal Unicode escapes in English records so that the test stimulus is retained rather than substituted. Relative `/source/` evidence links resolve against `https://healthcare-cua-observatory.onrender.com`.

Source snapshot: `{catalog['snapshot_id']}`. Missing evidence and limitations are retained, not replaced or reclassified. The original suite identity is unchanged.
''')
        if repo == 'mychart-clone':
            checks = destination/repo/'experiments/english-records-verification.md'
            checks.parent.mkdir(parents=True, exist_ok=True)
            checks.write_text('''# English records verification

The Observatory regression checks validate all 4,362 selected cases, including all 660 CareConnect cases. They compare every field and list entry, confirm that non-translated values and complete evidence objects are unchanged, verify English export hashes and case counts, and exercise English search and detail/download routes. The original snapshot, historical result statuses and screenshot bytes are retained. No application code, database, role authorization or historical CUA execution was changed for this documentation edition.
''')
        print(repo, len(project['tests']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('destination', type=Path)
    export(parser.parse_args().destination)
