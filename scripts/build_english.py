"""Build English downloads while retaining the original source snapshot."""
import gzip
import hashlib
import json
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from english import english, LANGUAGE_REVISION

def build():
    target = ROOT/'data/english/details'
    target.mkdir(parents=True, exist_ok=True)
    counts = {}
    for source in sorted((ROOT/'data/details').glob('*.jsonl.gz')):
        with gzip.open(source, 'rt', encoding='utf-8') as stream:
            rows = [english(json.loads(line)) for line in stream]
        raw = ''.join(json.dumps(row, ensure_ascii=False, separators=(',', ':'))+'\n' for row in rows).encode()
        (target/source.name).write_bytes(gzip.compress(raw, mtime=0))
        counts[source.name.split('.')[0]] = {'cases': len(rows), 'sha256': hashlib.sha256(raw).hexdigest()}
    report = {'language': 'en', 'revision': LANGUAGE_REVISION, 'projects': counts}
    (ROOT/'data/english/manifest.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps({'english_cases': sum(p['cases'] for p in counts.values()), 'projects': len(counts)}))
    return report

if __name__ == '__main__':
    build()
