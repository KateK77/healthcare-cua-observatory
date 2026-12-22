"""Normalize selected, pinned source records without changing benchmark definitions."""
import argparse
import csv
import hashlib
import io
import gzip
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATUSES = ('PASS', 'FAIL', 'BLOCKED', 'NOT_RUN', 'NOT_APPLICABLE', 'SKIPPED', 'ERROR', 'INTERRUPTED', 'INVALID')

def records(path):
    text = path.read_text(encoding='utf-8-sig')
    if path.suffix == '.csv':
        return list(csv.DictReader(io.StringIO(text)))
    if path.suffix == '.jsonl':
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    obj = json.loads(text)
    if isinstance(obj, list):
        return obj
    for key in ('tests', 'results', 'tasks', 'cases'):
        if isinstance(obj.get(key), list):
            return obj[key]
    raise ValueError(f'Unrecognized record structure: {path}')

def identifier(row):
    return row.get('test_id') or row.get('id') or row.get('Test ID')

def metrics(tests):
    counts = {s: 0 for s in STATUSES}
    counts.update(Counter(t['status'] for t in tests))
    total = len(tests)
    assessed = counts['PASS'] + counts['FAIL']
    attempted = total - counts['NOT_RUN']
    return {'total': total, 'counts': counts, 'assessed': assessed, 'recorded': attempted,
            'suite_pass_rate': round(100 * counts['PASS'] / total, 2) if total and attempted else None,
            'evaluated_pass_rate': round(100 * counts['PASS'] / assessed, 2) if assessed else None,
            'coverage': round(100 * assessed / total, 2) if total else 0}

def first(row, *keys):
    for key in keys:
        if row.get(key) not in (None, '', [], {}):
            return row[key]
    return ''

def build(source_root):
    configs = json.loads((ROOT / 'config/projects.json').read_text())
    projects = []
    for cfg in configs:
        base = source_root / cfg['repo']
        definitions = records(base / cfg['definition_path'])
        rows = records(base / cfg['result_path'])
        latest = {}
        attempts = Counter()
        for row in rows:
            rid = identifier(row)
            if not rid:
                raise ValueError(f'Missing result ID: {cfg["repo"]}')
            latest[rid] = row
            attempts[rid] += 1
        ids = [identifier(t) for t in definitions]
        assert len(ids) == cfg['total'] and len(set(ids)) == len(ids), cfg['repo']
        assert not (set(latest) - set(ids)), (cfg['repo'], 'foreign result IDs')
        prefix = f'https://github.com/KateK77/{cfg["repo"]}/blob/{cfg["commit"]}/'
        tests = []
        for sequence, case in enumerate(definitions, 1):
            tid = identifier(case)
            row = latest.get(tid, {})
            status = str(first(row, 'status', 'Status') or 'NOT_RUN').upper()
            status = {'N/A': 'NOT_APPLICABLE', 'NOT APPLICABLE': 'NOT_APPLICABLE'}.get(status, status)
            assert status in STATUSES, (tid, status)
            difficulty = str(case.get('difficulty', 'Unspecified'))
            difficulty = {'1': 'Easy', '2': 'Medium', '3': 'Hard', '4': 'Expert'}.get(difficulty, difficulty)
            tests.append({
                'id': tid, 'sequence': sequence,
                'title': first(case, 'title', 'task', 'goal', 'scenario', 'expected_result'),
                'module': first(case, 'module', 'domain', 'functional_category', 'category', 'requirement_module') or 'General',
                'difficulty': difficulty, 'status': status,
                'optional': bool(case.get('optional', row.get('optional', False))),
                'role': first(case, 'role', 'acting_roles', 'roles'),
                'preconditions': first(case, 'preconditions', 'initial_state', 'fixture_requirements'),
                'steps': first(case, 'steps', 'required_actions', 'expected_workflow', 'workflow', 'test_steps'),
                'expected': first(case, 'expected_result', 'expected_results', 'expected_final_state', 'goal'),
                'criteria': first(case, 'acceptance_criteria', 'pass_criteria', 'pass_fail_criteria'),
                'observed': first(row, 'observed_outcome', 'actual_result', 'actual', 'actual_observations', 'observed_result', 'actual_outcome', 'Observed Result', 'reason_code', 'checks'),
                'reason': first(row, 'failure_or_block_reason', 'block_reason', 'blocker_reason', 'failure_reason', 'failure', 'reason', 'Failure or Block Reason', 'failure_category', 'not_applicable_reason'),
                'limitations': first(row, 'limitations', 'evidence_limitation', 'coverage_limitations', 'evidence_status', 'provenance_annotation', 'commit_verification'),
                'recorded_at': first(row, 'ended_at', 'finished_at', 'end_timestamp', 'timestamp', 'recorded_at', 'Executed At (ISO8601)', 'updated_at'),
                'result_source': cfg.get('result_source_override') or prefix + cfg['result_path'],
                'definition_source': cfg.get('definition_source_override') or prefix + cfg['definition_path'],
            })
        item = dict(cfg)
        item['tests'] = tests
        item['metrics'] = metrics(tests)
        item['modules'] = sorted(set(t['module'] for t in tests))
        item['by_difficulty'] = {d: metrics([t for t in tests if t['difficulty'] == d]) for d in sorted(set(t['difficulty'] for t in tests))}
        item['definition_source'] = cfg.get('definition_source_override') or prefix + cfg['definition_path']
        item['result_source'] = cfg.get('result_source_override') or prefix + cfg['result_path']
        item['repository_url'] = f'https://github.com/KateK77/{cfg["repo"]}'
        item['source_hashes'] = {key: hashlib.sha256((base / cfg[key]).read_bytes()).hexdigest() for key in ('definition_path', 'result_path')}
        item['state'] = 'Not started' if item['metrics']['recorded'] == 0 else ('In progress' if item['metrics']['counts']['NOT_RUN'] else 'Recorded with blockers' if item['metrics']['counts']['BLOCKED'] else 'Recorded')
        if cfg['slug'] == 'pointclickcare' and not item['metrics']['recorded']:
            item['state'] = 'Preflight blocked'
        projects.append(item)
    payload = {'schema_version': 1, 'as_of': datetime.now(timezone.utc).isoformat(), 'projects': projects}
    # Content-addressed identity excludes packaging time.
    payload['snapshot_id'] = hashlib.sha256(json.dumps(projects, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:20]
    dest = ROOT / 'data/catalog.json.gz'
    dest.parent.mkdir(exist_ok=True)
    content = (json.dumps(payload, ensure_ascii=False, separators=(',', ':')) + '\n').encode()
    dest.write_bytes(gzip.compress(content, mtime=0))
    return payload

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--sources', type=Path, required=True)
    data = build(parser.parse_args().sources)
    for p in data['projects']:
        print(p['reference'], p['metrics'])
