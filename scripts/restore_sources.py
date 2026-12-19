"""Restore immutable imported inputs for a reproducible rebuild."""
import base64,gzip,hashlib,json,sys,zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from evidence import archive_index,Parts
from build_catalog import ROOT

def restore(destination):
    manifest=[];sources=destination/'sources';recovered=destination/'recovered'
    for cfg in json.loads((ROOT/'config/projects.json').read_text()):
        slug=cfg['slug'];base=sources/cfg['repo'];tree=[]
        with Parts(slug) as parts,zipfile.ZipFile(parts) as archive:
            for e in archive_index(slug)['entries']:
                origin=e['origin'];target=None
                if origin.startswith('Recovered original archive: '):
                    original=origin.split(': ',1)[1];member=e['path'][len(original)+1:]
                    target=recovered/slug/Path(original).stem/member
                    manifest.append(dict(group=slug,archive=original,member=member,path=str(target.resolve()),size=e['size'],sha256=e['sha256']))
                elif origin.startswith('Pinned GitHub'):
                    tree.append(dict(path=e['path'],sha=e['git_sha'],size=e['size'],type='blob'))
                    if e.get('sha256'):target=base/e['path']
                elif origin.startswith('Previously selected'):target=base/'evaluation'/e['name']
                if target is not None:
                    target.parent.mkdir(parents=True,exist_ok=True);body=archive.read(e['sha256'])
                    assert hashlib.sha256(body).hexdigest()==e['sha256'];target.write_bytes(body)
        base.mkdir(parents=True,exist_ok=True)
        supplement=ROOT/'data/supplemental'/(slug+'.json.gz')
        if supplement.exists():
            for e in json.loads(gzip.decompress(supplement.read_bytes())):
                body=base64.b64decode(e['content'])
                assert hashlib.sha1(b'blob '+str(len(body)).encode()+b'\0'+body).hexdigest()==e['git_sha']
                target=base/e['path'];target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(body)
        if tree:(base/'.source-tree.json').write_text(json.dumps(tree))
    recovered.mkdir(parents=True,exist_ok=True);(recovered/'manifest.json').write_text(json.dumps(manifest))
    return sources,recovered

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('destination',type=Path);args=p.parse_args()
    print(restore(args.destination.resolve()))
