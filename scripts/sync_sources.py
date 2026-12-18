"""Fetch pinned files or explicitly advance refs, then rebuild the catalog.

Private repositories need a read-only GITHUB_TOKEN in the environment.
No source token is required by the deployed public website.
"""
import argparse
import base64
import json
import os
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path
from build_catalog import ROOT, build

def api(path):
    headers={'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28','User-Agent':'healthcare-cua-observatory'}
    if os.environ.get('GITHUB_TOKEN'):
        headers['Authorization']='Bearer '+os.environ['GITHUB_TOKEN']
    with urllib.request.urlopen(urllib.request.Request('https://api.github.com'+path,headers=headers),timeout=60) as response:
        return json.load(response)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--latest',action='store_true',help='Explicitly advance configured branch heads; review the diff before publication.')
    parser.add_argument('--project', action='append', default=[], metavar='SLUG', help='With --latest, advance only this project. Repeat for several projects; other commits stay pinned.')
    args=parser.parse_args()
    config_path=ROOT/'config/projects.json'
    original=config_path.read_text()
    configs=json.loads(original)
    selected = set(args.project)
    unknown = selected - {p['slug'] for p in configs}
    if unknown:
        parser.error('Unknown project: ' + ', '.join(sorted(unknown)))
    if selected and not args.latest:
        parser.error('--project requires --latest')
    with tempfile.TemporaryDirectory() as temporary:
        for p in configs:
            if args.latest and (not selected or p['slug'] in selected):
                p['commit']=api('/repos/KateK77/'+p['repo']+'/branches/'+urllib.parse.quote(p['branch'],safe=''))['commit']['sha']
            for key in ('definition_path','result_path'):
                path=p[key]
                data=api('/repos/KateK77/'+p['repo']+'/contents/'+urllib.parse.quote(path,safe='/')+'?ref='+p['commit'])
                if data.get('encoding')!='base64':
                    data=api('/repos/KateK77/'+p['repo']+'/git/blobs/'+data['sha'])
                target=Path(temporary)/p['repo']/path
                target.parent.mkdir(parents=True,exist_ok=True)
                target.write_bytes(base64.b64decode(data['content']))
        try:
            config_path.write_text(json.dumps(configs,indent=2)+'\n')
            catalog=build(Path(temporary))
        except Exception:
            config_path.write_text(original)
            raise
        print('Built snapshot',catalog['snapshot_id'],'from',len(configs),'projects. Review changes before committing.')

if __name__=='__main__':main()
