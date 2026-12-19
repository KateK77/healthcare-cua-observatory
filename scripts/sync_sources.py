"""Refresh selected recorded results without losing other suites or evidence."""
import argparse,base64,hashlib,json,os,tempfile,urllib.parse,urllib.request
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from build_catalog import ROOT
from build_details import main as rebuild,ROOTS
from restore_sources import restore

def api(path):
    headers={'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28','User-Agent':'healthcare-cua-observatory'}
    if os.environ.get('GITHUB_TOKEN'):headers['Authorization']='Bearer '+os.environ['GITHUB_TOKEN']
    with urllib.request.urlopen(urllib.request.Request('https://api.github.com'+path,headers=headers),timeout=90) as r:return json.load(r)

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--latest',action='store_true');parser.add_argument('--project',action='append',default=[])
    args=parser.parse_args();path=ROOT/'config/projects.json';original=path.read_text();configs=json.loads(original)
    selected=set(args.project);unknown=selected-{p['slug'] for p in configs}
    if unknown:parser.error('Unknown project: '+', '.join(sorted(unknown)))
    if selected and not args.latest:parser.error('--project requires --latest')
    if selected & {'mychart','pubmed'}:parser.error('MyChart 660 and PubMed 500 require their original result archives, not a different GitHub suite.')
    with tempfile.TemporaryDirectory() as td:
        sources,recovered=restore(Path(td))
        try:
            for cfg in configs:
                if not args.latest or (selected and cfg['slug'] not in selected) or cfg.get('source_type')=='recovered_archive':continue
                repo='/repos/KateK77/'+cfg['repo'];head=api(repo+'/branches/'+urllib.parse.quote(cfg['branch'],safe=''))['commit']['sha']
                if head==cfg['commit']:continue
                tree=api(repo+'/git/trees/'+head+'?recursive=1')
                if tree.get('truncated'):raise RuntimeError('Truncated source tree: '+cfg['repo'])
                entries=[e for e in tree['tree'] if e['type']=='blob' and e['path'].startswith(ROOTS[cfg['slug']])]
                base=sources/cfg['repo'];(base/'.source-tree.json').write_text(json.dumps(entries))
                candidates=[e for e in entries if Path(e['path']).suffix.lower() in ('.json','.jsonl','.csv','.md','.txt') or (cfg['private_source'] and Path(e['path']).suffix.lower() in ('.png','.jpg','.jpeg','.webp'))]
                def fetch(e):
                    dest=base/e['path']
                    if dest.exists():
                        b=dest.read_bytes()
                        if hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==e['sha']:return
                    value=api(repo+'/git/blobs/'+e['sha']);body=base64.b64decode(value['content'])
                    assert hashlib.sha1(b'blob '+str(len(body)).encode()+b'\0'+body).hexdigest()==e['sha']
                    dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(body)
                with ThreadPoolExecutor(max_workers=4) as executor:list(executor.map(fetch,candidates))
                cfg['commit']=head
            path.write_text(json.dumps(configs,indent=2)+'\n');catalog=rebuild(sources,recovered)
        except Exception:path.write_text(original);raise
    print('Built',catalog['snapshot_id'],'— review changes and test before publishing.')

if __name__=='__main__':main()
