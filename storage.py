"""Immutable catalog snapshots in PostgreSQL; fixture mode is explicit and local only."""
import json
import gzip
import os
from functools import lru_cache
from pathlib import Path
import psycopg
from psycopg.types.json import Jsonb

CATALOG = Path(__file__).parent / 'data/catalog.json.gz'

class Store:
    def __init__(self):
        self.database_url = os.environ.get('DATABASE_URL')
        self.fixture = os.environ.get('DATA_MODE') == 'fixture'
        if not self.database_url and not self.fixture:
            raise RuntimeError('DATABASE_URL is required. For local previews only, set DATA_MODE=fixture.')
        if os.environ.get('RENDER') and self.fixture:
            raise RuntimeError('Fixture mode is not permitted on Render.')
        self.catalog = json.loads(gzip.decompress(CATALOG.read_bytes()))
        self.snapshot_id = self.catalog['snapshot_id']

    def connect(self):
        conn = psycopg.connect(self.database_url, connect_timeout=15)
        # Neon transaction pooling rejects this parameter in the startup packet.
        # Set it inside the transaction instead; it resets when the transaction ends.
        conn.execute("SET LOCAL statement_timeout = '15s'")
        return conn

    def initialize(self):
        if self.fixture:
            return
        with self.connect() as conn:
            conn.execute('CREATE TABLE IF NOT EXISTS catalog_snapshots (id text PRIMARY KEY, captured_at timestamptz NOT NULL, metadata jsonb NOT NULL)')
            conn.execute('CREATE TABLE IF NOT EXISTS catalog_projects (snapshot_id text REFERENCES catalog_snapshots(id), slug text NOT NULL, position integer NOT NULL, payload jsonb NOT NULL, PRIMARY KEY(snapshot_id, slug))')
            conn.execute('CREATE TABLE IF NOT EXISTS catalog_cases (snapshot_id text NOT NULL, project_slug text NOT NULL, test_id text NOT NULL, position integer NOT NULL, payload jsonb NOT NULL, PRIMARY KEY(snapshot_id, project_slug, test_id), FOREIGN KEY(snapshot_id, project_slug) REFERENCES catalog_projects(snapshot_id, slug))')
            conn.execute('CREATE TABLE IF NOT EXISTS catalog_case_details (snapshot_id text NOT NULL, project_slug text NOT NULL, test_id text NOT NULL, payload jsonb NOT NULL, PRIMARY KEY(snapshot_id, project_slug, test_id), FOREIGN KEY(snapshot_id, project_slug, test_id) REFERENCES catalog_cases(snapshot_id, project_slug, test_id))')
            conn.execute('INSERT INTO catalog_snapshots VALUES (%s, %s, %s) ON CONFLICT DO NOTHING', (self.snapshot_id, self.catalog['as_of'], Jsonb({'schema_version': self.catalog['schema_version']})))
            for index, project in enumerate(self.catalog['projects']):
                public = {k: v for k, v in project.items() if k != 'tests'}
                conn.execute('INSERT INTO catalog_projects VALUES (%s, %s, %s, %s) ON CONFLICT DO NOTHING', (self.snapshot_id, project['slug'], index, Jsonb(public)))
                with conn.cursor() as cur:
                    cur.executemany('INSERT INTO catalog_cases VALUES (%s, %s, %s, %s, %s) ON CONFLICT DO NOTHING', [(self.snapshot_id, project['slug'], t['id'], t['sequence'], Jsonb(t)) for t in project['tests']])
                detail_count = conn.execute('SELECT count(*) FROM catalog_case_details WHERE snapshot_id=%s AND project_slug=%s', (self.snapshot_id, project['slug'])).fetchone()[0]
                if detail_count != len(project['tests']):
                    with conn.cursor() as cur:
                        cur.executemany('INSERT INTO catalog_case_details VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING', ((self.snapshot_id, project['slug'], t['id'], Jsonb(t)) for t in self.detail_rows(project['slug'])))
            actual = conn.execute('SELECT count(*) FROM catalog_cases WHERE snapshot_id=%s', (self.snapshot_id,)).fetchone()[0]
            expected = sum(len(p['tests']) for p in self.catalog['projects'])
            if actual != expected:
                raise RuntimeError('Incomplete database snapshot')
            actual_details = conn.execute('SELECT count(*) FROM catalog_case_details WHERE snapshot_id=%s', (self.snapshot_id,)).fetchone()[0]
            if actual_details != expected:
                raise RuntimeError('Incomplete detailed-record snapshot')

    def projects(self):
        if self.fixture:
            return [{k: v for k, v in p.items() if k != 'tests'} for p in self.catalog['projects']]
        with self.connect() as conn:
            return [r[0] for r in conn.execute('SELECT payload FROM catalog_projects WHERE snapshot_id=%s ORDER BY position', (self.snapshot_id,)).fetchall()]

    def cases(self, slug):
        if self.fixture:
            return next((p['tests'] for p in self.catalog['projects'] if p['slug'] == slug), [])
        with self.connect() as conn:
            return [r[0] for r in conn.execute('SELECT payload FROM catalog_cases WHERE snapshot_id=%s AND project_slug=%s ORDER BY position', (self.snapshot_id, slug)).fetchall()]

    def detail_rows(self, slug):
        path = CATALOG.parent / 'details' / (slug + '.jsonl.gz')
        with gzip.open(path, 'rt', encoding='utf-8') as f:
            for line in f:
                yield json.loads(line)

    @lru_cache(maxsize=1)
    def fixture_details(self, slug):
        return {row['id']:row for row in self.detail_rows(slug)}

    def detail(self, slug, test_id):
        if self.fixture:
            return self.fixture_details(slug).get(test_id)
        with self.connect() as conn:
            row=conn.execute('SELECT payload FROM catalog_case_details WHERE snapshot_id=%s AND project_slug=%s AND test_id=%s', (self.snapshot_id,slug,test_id)).fetchone()
            return row[0] if row else None

    def status(self):
        if self.fixture:
            return {'storage': 'local fixture', 'snapshot': self.snapshot_id, 'projects': len(self.catalog['projects']), 'cases': sum(len(p['tests']) for p in self.catalog['projects'])}
        with self.connect() as conn:
            projects = conn.execute('SELECT count(*) FROM catalog_projects WHERE snapshot_id=%s', (self.snapshot_id,)).fetchone()[0]
            cases = conn.execute('SELECT count(*) FROM catalog_cases WHERE snapshot_id=%s', (self.snapshot_id,)).fetchone()[0]
            details = conn.execute('SELECT count(*) FROM catalog_case_details WHERE snapshot_id=%s', (self.snapshot_id,)).fetchone()[0]
        return {'details':details, 'storage': 'postgresql', 'snapshot': self.snapshot_id, 'projects': projects, 'cases': cases}

if __name__ == '__main__':
    store = Store()
    store.initialize()
    print(json.dumps(store.status()))
