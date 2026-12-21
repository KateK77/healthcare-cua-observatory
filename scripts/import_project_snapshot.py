"""Import one locally verified, pinned source tree without rebuilding other projects.

The existing detailed-record importer runs in an isolated staging directory.
Earlier mirrored bytes remain in the new source archive, preserving old URLs.
Source files must already be available locally with a Git .source-tree.json.
"""
import argparse
import gzip
import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build_catalog
import build_details
from evidence import Parts, archive_index
import zipfile


def import_project(slug, sources, commit, note, state=None):
    config_path = ROOT / 'config/projects.json'
    configs = json.loads(config_path.read_text())
    cfg = next(p.copy() for p in configs if p['slug'] == slug)
    if cfg.get('source_type') == 'recovered_archive':
        raise ValueError('Recovered archive suites require their original import workflow.')
    old = json.loads(gzip.decompress((ROOT / 'data/catalog.json.gz').read_bytes()))
    prior_project = next(p for p in old['projects'] if p['slug'] == slug)
    source = sources.resolve() / cfg['repo']
    definitions = build_catalog.records(source / cfg['definition_path'])
    prior_details = [json.loads(line) for line in gzip.open(ROOT / f'data/details/{slug}.jsonl.gz', 'rt')]
    assert {build_catalog.identifier(d): d for d in definitions} == {
        d['id']: d['original_definition'] for d in prior_details
    }, 'Frozen test definitions changed; do not silently switch benchmarks.'
    cfg.update(commit=commit, note=note)
    previous_roots = build_catalog.ROOT, build_details.ROOT
    with tempfile.TemporaryDirectory() as directory:
        stage = Path(directory)
        (stage / 'config').mkdir()
        (stage / 'data').mkdir()
        (stage / 'config/projects.json').write_text(json.dumps([cfg]))
        recovered = stage / 'recovered'
        recovered.mkdir()
        manifest = []
        # Carry forward all earlier source bytes, not only currently referenced files.
        with Parts(slug) as stream, zipfile.ZipFile(stream) as archive:
            for entry in archive_index(slug)['entries']:
                if not entry.get('sha256'):
                    continue
                body = archive.read(entry['sha256'])
                assert hashlib.sha256(body).hexdigest() == entry['sha256']
                target = recovered / 'previous' / entry['path']
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(body)
                manifest.append(dict(group=slug, archive='previous-import-' + old['snapshot_id'],
                                     member=entry['path'], path=str(target)))
        (recovered / 'manifest.json').write_text(json.dumps(manifest))
        try:
            build_catalog.ROOT = build_details.ROOT = stage
            fresh = build_details.main(sources, recovered)
        finally:
            build_catalog.ROOT, build_details.ROOT = previous_roots
        project = fresh['projects'][0]
        if state:
            project['state'] = state
        assert project['total'] == prior_project['total']
        updated = dict(old, as_of=fresh['as_of'])
        updated['projects'] = [project if p['slug'] == slug else p for p in old['projects']]
        updated['snapshot_id'] = build_details.digest(build_details.dumps(updated['projects']).encode())[:20]
        for p in old['projects']:
            if p['slug'] != slug:
                assert p == next(q for q in updated['projects'] if q['slug'] == p['slug'])
        audit_path = ROOT / 'data/import-audit.json'
        audit = json.loads(audit_path.read_text())
        fresh_audit = json.loads((stage / 'data/import-audit.json').read_text())[0]
        audit = [fresh_audit if row['project'] == slug else row for row in audit]
        shutil.copytree(stage / f'data/archives/{slug}', ROOT / f'data/archives/{slug}', dirs_exist_ok=True)
        shutil.copy2(stage / f'data/details/{slug}.jsonl.gz', ROOT / f'data/details/{slug}.jsonl.gz')
        # All latest structured inputs are now mirrored in the new archive.
        # Do not let an older supplemental copy overwrite them during restoration.
        (ROOT / f'data/supplemental/{slug}.json.gz').write_bytes(gzip.compress(b'[]', mtime=0))
        config_path.write_text(json.dumps([cfg if p['slug'] == slug else p for p in configs], indent=2) + '\n')
        audit_path.write_text(json.dumps(audit, indent=2) + '\n')
        (ROOT / 'data/catalog.json.gz').write_bytes(gzip.compress(build_details.dumps(updated).encode(), mtime=0))
    print(json.dumps({'snapshot': updated['snapshot_id'], 'project': slug, 'metrics': project['metrics']}))
    return updated


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--project', required=True)
    parser.add_argument('--sources', type=Path, required=True)
    parser.add_argument('--commit', required=True)
    parser.add_argument('--note', required=True)
    parser.add_argument('--state')
    args = parser.parse_args()
    import_project(args.project, args.sources, args.commit, args.note, args.state)
