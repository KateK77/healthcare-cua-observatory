"""Build auditable detail records and byte-preserving evidence archives.

Inputs are read-only recovered archives plus pinned GitHub trees/files. Duplicate
snapshots retain every source reference; they are never counted as extra reruns.
"""
import argparse, csv, gzip, hashlib, io, json, re, zipfile
from pathlib import Path
from collections import defaultdict
from urllib.parse import quote, unquote
from build_catalog import ROOT, build, records, identifier, first

ROOTS = {
 'epic':'docs/testing/cua288-v3/', 'openevidence':'experiments/round-03/cua-evaluation/',
 'waystar':'docs/research/v3/independent-cua-395/',
 'athenaone':'experiments/round-03/cua-evaluation/athenaflow-v3-independent-472/',
 'abridge':'experiments/round-03/cua-evaluation/clinicalbridge-v3-independent-265/',
 'pointclickcare':'experiments/round-03/cua-evaluation/independent-449/',
 'zocdoc':'experiments/round-03/cua-evaluation/independent-carematch-v3/',
 'ada-health':'experiments/round-03/cua-evaluation/adacare-v3-independent-319/',
 'epic-rover':'experiments/round-03/cua-evaluation/careflow-rover-v3-independent-cua-360-20261210/',
}
IMAGE_EXT={'.png','.jpg','.jpeg','.webp'}
ID_RE=re.compile(r'(?<![A-Za-z0-9])(?:ME3-CUA-\d{4}|CC3-\d{3}-[1-4]|MR3-\d{3}-[1-4]|(?:CF|CFE3|OE3|RP3|AF3|CB3|CP3|CM3|ADA3|CFR3)-\d{3})(?![\d-])')

def dumps(v):return json.dumps(v,ensure_ascii=False,separators=(',',':'))
def digest(b):return hashlib.sha256(b).hexdigest()
def read_json(path):
    if path.suffix=='.csv':return list(csv.DictReader(io.StringIO(path.read_text(encoding='utf-8-sig'))))
    if path.suffix=='.jsonl':return [json.loads(l) for l in path.read_text(encoding='utf-8-sig').splitlines() if l.strip()]
    return json.loads(path.read_text(encoding='utf-8-sig'))
def parsed(row):
    # CSV structured fields remain available verbatim in the source download.
    out={}
    for k,v in row.items():
        if isinstance(v,str) and v[:1] in ('[','{'):
            try:v=json.loads(v)
            except (ValueError,TypeError):pass
        out[k]=v
    return out
def find_records(obj,ids):
    if isinstance(obj,dict):
        tid=identifier(obj)
        if isinstance(tid,str) and tid in ids:
            yield tid,parsed(obj)
            return
        for key,value in obj.items():
            if key in ids and isinstance(value,dict):yield key,parsed(value)
            else:yield from find_records(value,ids)
    elif isinstance(obj,list):
        for value in obj:yield from find_records(value,ids)
def strings(obj):
    if isinstance(obj,str):yield obj
    elif isinstance(obj,dict):
        for v in obj.values():yield from strings(v)
    elif isinstance(obj,list):
        for v in obj:yield from strings(v)
def meaningful(row):
    status=str(first(row,'status','Status')).upper()
    if status and status!='NOT_RUN':return True
    return any(row.get(k) for k in ('event','event_type','actions','action_trace','actual_result','observed_result','actual','observed_outcome','actual_observations','criteria_results','assertions','checks','failure'))
def observation(row):return first(row,'observed_result','observed_outcome','actual_result','actual','actual_observations','actual_outcome','retest_actual_result','checks','after_state','after')
def reason(row):return first(row,'failure_or_block_reason','failure_reason','failure','block_reason','blocker_reason','failure_attribution','reason','reason_code','not_applicable_reason','blocker_detail')
def criteria(row):return first(row,'criteria_results','acceptance_checks','assertions','criterion_observations','criteria_observations','acceptance_results','acceptance_observations','checks','criteria')

class Archive:
    def __init__(self,slug):
        self.slug=slug;self.entries=[];self.paths={};self.by_hash={};self.files={}
    def add(self,path,label,origin,git_sha=None):
        data=path.read_bytes();sha=digest(data)
        name=Path(label).name
        entry=dict(path=label,name=name,sha256=sha,size=len(data),origin=origin,
                   url=f'/source/{self.slug}/{sha}/{quote(name)}',image=path.suffix.lower() in IMAGE_EXT)
        entry['git_sha']=git_sha or hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
        self.entries.append(entry);self.paths[label]=entry;self.by_hash[sha]=entry;self.files.setdefault(sha,path)
        return entry
    def external(self,e,cfg):
        url=f'https://github.com/KateK77/{cfg["repo"]}/blob/{cfg["commit"]}/{quote(e["path"],safe="/")}'
        row=dict(path=e['path'],name=Path(e['path']).name,size=e.get('size'),git_sha=e['sha'],url=url,
                 origin='Pinned GitHub file',image=Path(e['path']).suffix.lower() in IMAGE_EXT,private=cfg['private_source'])
        if row['image'] and not row['private']:
            row['image_url']=url.replace('https://github.com/','https://raw.githubusercontent.com/').replace('/blob/','/')
        self.entries.append(row);self.paths[e['path']]=row
        return row
    def pack(self):
        folder=ROOT/'data/archives'/self.slug;folder.mkdir(parents=True,exist_ok=True)
        tmp=folder/'bundle.zip'
        with zipfile.ZipFile(tmp,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for sha,path in sorted(self.files.items()):
                info=zipfile.ZipInfo(sha,(2026,1,1,0,0,0));info.compress_type=zipfile.ZIP_STORED if path.suffix.lower() in IMAGE_EXT else zipfile.ZIP_DEFLATED
                z.writestr(info,path.read_bytes())
        # One MiB pieces avoid oversized GitHub connector payloads; standard ZIP
        # bytes can be recovered by concatenating parts in numeric order.
        part_size=1024*1024
        with tmp.open('rb') as f:
            n=0
            while chunk:=f.read(part_size):
                (folder/f'part-{n:04d}').write_bytes(chunk);n+=1
        meta={'part_size':part_size,'size':tmp.stat().st_size,'parts':n,'sha256':digest(tmp.read_bytes()),'entries':self.entries}
        (folder/'index.json.gz').write_bytes(gzip.compress(dumps(meta).encode(),mtime=0));tmp.unlink()
        for p in folder.glob('part-*'):
            if int(p.name[5:])>=n:p.unlink()
        return meta

def main(source_root,recovered,pack=True):
    source_root=source_root.resolve();recovered=recovered.resolve()
    config_path=ROOT/'config/projects.json';configs=json.loads(config_path.read_text())
    manifest=json.loads((recovered/'manifest.json').read_text())
    archive_by_group=defaultdict(list)
    for e in manifest:archive_by_group[e['group']].append(e)
    source_lookup={};archives={}
    for cfg in configs:
        slug=cfg['slug'];a=Archive(slug);archives[slug]=a
        preserved_paths = None
        if not pack:
            index = ROOT/'data/archives'/slug/'index.json.gz'
            preserved_paths = {e['path'] for e in json.loads(gzip.decompress(index.read_bytes()))['entries'] if e.get('sha256')}
        # Every recovered file is preserved, including logs, prior snapshots and
        # reports not directly referenced by an individual test.
        for e in archive_by_group[slug]:
            p=Path(e['path']);label=e['archive']+'/'+e['member']
            entry=a.add(p,label,'Recovered original archive: '+e['archive']);source_lookup[str(p)]=entry
        base=source_root/cfg['repo'];tree=base/'.source-tree.json'
        if tree.exists():
            entries=json.loads(tree.read_text());local_by_git={}
            for e in entries:
                p=base/e['path']
                if p.exists() and p.is_file():local_by_git[e['sha']]=p
            for e in entries:
                if not e['path'].startswith(ROOTS.get(slug,'__none__')):continue
                p=local_by_git.get(e['sha'])
                if p and (preserved_paths is None or e['path'] in preserved_paths):
                    data=p.read_bytes()
                    actual=hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
                    if actual!=e['sha']:raise ValueError('Source byte mismatch: '+str(p))
                    entry=a.add(p,e['path'],'Pinned GitHub commit '+cfg['commit'],e['sha']);source_lookup[str(base/e['path'])]=entry
                else:a.external(e,cfg)
        # Keep the mistakenly selected 100-case files accessible as a distinct
        # historical suite. They never affect the corrected primary denominator.
        if slug in ('mychart','pubmed'):
            for p in sorted(base.glob('evaluation/*.json')):
                entry=a.add(p,'previous-100-case-suite/'+p.name,'Previously selected separate 100-case suite');source_lookup[str(p)]=entry

    for cfg in configs:
        if cfg['slug'] not in ('mychart','pubmed'):continue
        slug=cfg['slug'];a=archives[slug]
        if slug=='mychart':
            directory=recovered/'mychart/CareConnect_Batch_034_Results/CareConnect_Batch_034'
            definition=directory/'frozen_benchmark_660.json';result=directory/'progress_checkpoint.json';total=660
            suite='CareConnect 3.0 · 660';note='Original 165 scenarios × four UI variants. Recovered all 34 batch archives and the final 660-case checkpoint. The separate 100-case suite remains in the source archive and is excluded from these metrics.'
        else:
            directory=recovered/'pubmed/MedResearch_3_CUA_Final_Results/MedResearch_3_CUA_Final_Results'
            definition=directory/'benchmark/MedResearch_3_Benchmark_500.json';result=directory/'results/Results_500_Latest.json';total=500
            suite='MedResearch 3.0 · 500';note='Original 125 scenarios × four UI variants. Includes all 23 batches and the 147-case blocked-item review; review scope is preserved and is not presented as 147 full reruns. The separate 100-case suite is excluded.'
        base=source_root/cfg['repo'];(base/'recovered').mkdir(exist_ok=True)
        (base/'recovered/definitions.json').write_bytes(definition.read_bytes());(base/'recovered/results.json').write_bytes(result.read_bytes())
        cfg.update(total=total,suite=suite,note=note,source_type='recovered_archive',commit='',definition_path='recovered/definitions.json',result_path='recovered/results.json',definition_source_override=source_lookup[str(definition)]['url'],result_source_override=source_lookup[str(result)]['url'])
    config_path.write_text(json.dumps(configs,indent=2)+'\n')
    catalog=build(source_root)
    audits=[]
    for cfg,project in zip(configs,catalog['projects']):
        slug=cfg['slug'];a=archives[slug];base=source_root/cfg['repo']
        definitions={identifier(r):r for r in records(base/cfg['definition_path'])};ids=set(definitions)
        current={identifier(r):parsed(r) for r in records(base/cfg['result_path'])}
        history={tid:{} for tid in ids};related=defaultdict(dict);case_refs=defaultdict(lambda:defaultdict(dict))
        def add_record(tid,row,entry):
            if not meaningful(row):return
            key=digest(dumps(row).encode())
            if key not in history[tid]:
                history[tid][key]={'record_hash':key,'status':first(row,'status','Status'),'timestamp':first(row,'timestamp','ended_at','finished_at','recorded_at','end_timestamp'),'kind':'Attempt/event' if any(row.get(k) for k in ('attempt_id','attempt_number','event','event_type')) else 'Recorded snapshot / review','record':row,'sources':[]}
            if entry['url'] not in {s['url'] for s in history[tid][key]['sources']}:history[tid][key]['sources'].append({'path':entry['path'],'url':entry['url']})
        # Parse every available structured record; source archives preserve the
        # original full files, including non-case-level audit/setup entries.
        for entry in a.entries:
            local=a.files.get(entry.get('sha256'))
            if not local:
                candidate=base/entry['path']
                if candidate.is_file():
                    body=candidate.read_bytes()
                    if hashlib.sha1(b'blob '+str(len(body)).encode()+b'\0'+body).hexdigest()==entry.get('git_sha'):
                        local=candidate
            if not local:continue
            for tid in set(ID_RE.findall(entry['path']))&ids:related[tid][entry['url']]=entry
            if local.suffix not in ('.json','.jsonl','.csv'):continue
            if any(word in entry['path'].lower() for word in ('benchmark','test_cases/','frozen/','frozen-suite/','definitions','frozen_benchmark','core_scenarios')):continue
            try:obj=read_json(local)
            except (ValueError,UnicodeError):continue
            found=list(find_records(obj,ids))
            # Per-case native/error files can omit their ID.
            if not found and isinstance(obj,dict):
                name_ids=set(ID_RE.findall(entry['path']))&ids
                if len(name_ids)==1 and meaningful(obj):found=[(next(iter(name_ids)),obj)]
            for tid,row in found:
                add_record(tid,row,entry)
                if slug=='mychart' and entry['name']=='results.json' and len(found)<=40:
                    parent=str(Path(entry['path']).parent)
                    for ref in strings(row.get('evidence',[])):
                        target=a.paths.get(parent+'/'+ref)
                        if target:case_refs[tid][ref][target['url']]=target

        for tid,row in current.items():
            add_record(tid,row,{'url':project['result_source'],'path':cfg['result_path']})
        # Index known filenames so references are only linked to existing files.
        names=defaultdict(list)
        for e in a.entries:names[e['name']].append(e)
        def resolve(ref,source_paths,tid):
            ref=unquote(ref.replace('\\','/')).strip(' \t\n`\"\'')
            if ref in a.paths:return [a.paths[ref]]
            if slug=='mychart' and ref in case_refs[tid]:return list(case_refs[tid][ref].values())
            candidates=[e for e in names.get(Path(ref).name,[]) if e['path'].endswith('/'+ref) or e['name']==ref]
            if len(candidates)<=1:return candidates
            if slug=='mychart':return []
            # A batch's relative screenshot paths are scoped to that batch, not
            # matched against an identically named screenshot from another run.
            scoped=[]
            for src in sorted(source_paths,key=lambda s:(not s.endswith('/results.json'),s)):
                parent=str(Path(src).parent)
                scoped=[e for e in candidates if e['path'].startswith(parent+'/')]
                if scoped:return list({e['url']:e for e in scoped}.values())
            if scoped:return list({e['url']:e for e in scoped}.values())
            exact=[e for e in candidates if tid in e['path']]
            if exact:return exact
            if len({e.get('sha256',e.get('git_sha')) for e in candidates})==1:return candidates[:1]
            return []
        details=[];unresolved_count=0
        for test in project['tests']:
            tid=test['id'];row=current.get(tid,{})
            hs=list(history[tid].values())
            hs.sort(key=lambda r:(str(r.get('timestamp') or ''),r['sources'][0]['path']))
            matching=[h['record'] for h in hs if str(h['status']).upper()==test['status']]
            richer=sorted(matching,key=lambda r:(bool(criteria(r)),len(dumps(r))),reverse=True)
            cr=criteria(row) or next((criteria(r) for r in richer if criteria(r)),None)
            criterion_basis='Current source record' if criteria(row) else ('Historical record with the same overall status; see original history below.' if cr else '')
            # Preserve raw current values; supplement only missing presentation fields.
            test['observed']=test['observed'] or next((observation(r) for r in richer if observation(r)), '')
            test['reason']=test['reason'] or next((reason(r) for r in richer if reason(r)), '')
            if slug == 'epic' and tid.startswith('CFE3-'):
                if not test['observed']:
                    test['observed'] = [c.get('actual_observation') for c in row.get('criteria', []) if c.get('actual_observation')]
                if test['status'] == 'BLOCKED' and not test['reason']:
                    test['reason'] = {'code': row.get('blocker_code'), 'unverified_checks': [c.get('actual_observation') for c in row.get('criteria', []) if c.get('status') != 'PASS']}
            if isinstance(test['reason'],str) and 'Benchmark authored; no application test executed' in test['reason'] and test['status']!='NOT_RUN':
                alternatives=[first(r,'failure_reason','failure','failure_or_block_reason','reason_code') for r in richer]
                test['reason']=next((v for v in alternatives if v),'See recorded acceptance results and observations.')

            evidence=dict(related[tid]);missing=set()
            for h in hs:
                paths=[s['path'] for s in h['sources']]
                for value in strings(h['record']):
                    # Exact paths, semicolon-separated paths, and Markdown links.
                    refs=re.findall(r'(?:[A-Za-z0-9_.:/\\%-]+/)*[A-Za-z0-9_().% -]+\.(?:png|jpe?g|webp|txt|json|jsonl)(?=[;\s\]\)\"\']|$)',value,re.I)
                    for ref in refs:
                        ref=ref.strip()
                        matches=resolve(ref,paths,tid)
                        if matches:
                            for e in matches:evidence[e['url']]=e
                        elif Path(ref).suffix.lower() in IMAGE_EXT:missing.add(ref)
            grouped={}
            for e in evidence.values():
                if not e['image']:continue
                key=e.get('git_sha') or e.get('sha256') or e['url']
                if key not in grouped:grouped[key]=dict(e,source_paths=[])
                grouped[key]['source_paths'].append(e['path'])
            images=list(grouped.values())
            missing={ref for ref in missing if not any(any(path.endswith('/'+ref) or path==ref for path in e['source_paths']) for e in images)}
            docs=[e for e in evidence.values() if not e['image']]
            limitations={k:v for k,v in row.items() if v and any(w in k.lower() for w in ('limitation','gap','scope','provenance','recovery','verification'))}
            actual_actions=first(row,'actual_steps','action_trace','operation_steps','actions','requested_action_log','actual_actions')
            if slug == 'epic' and tid.startswith('CFE3-') and not actual_actions:
                attempts=[r for r in richer if r.get('attempt_id') == row.get('latest_attempt_id') and r.get('finished_at')]
                actual_actions=next((r.get('actual_actions') for r in attempts if r.get('actual_actions')), '')
            d=dict(test,original_definition=definitions[tid],current_record=row,criterion_results=cr,criterion_result_basis=criterion_basis,
                   actual_actions=actual_actions,
                   history=hs,evidence=images,related_files=docs,unresolved_references=sorted(missing),recorded_limitations=limitations,
                   detail_policy='Original outcomes are unchanged. Historical entries include snapshots, attempts, events and scoped reviews; record count is not a rerun count.')
            test.update(history_count=len(hs),evidence_count=len(images),has_criterion_results=bool(cr))
            details.append(d);unresolved_count+=len(missing)
        folder=ROOT/'data/details';folder.mkdir(exist_ok=True)
        body=''.join(dumps(d)+'\n' for d in details).encode()
        (folder/f'{slug}.jsonl.gz').write_bytes(gzip.compress(body,mtime=0))
        project['detail_hash']=digest(body)
        project['archive_url']=f'/sources/{slug}'
        project['archive_stats']={'files':len(a.entries),'mirrored':len(a.files),'historical_records':sum(len(d['history']) for d in details),'evidence_links':sum(len(d['evidence']) for d in details),'unresolved_references':unresolved_count}
        audits.append({'project':slug,'cases':len(details),**project['archive_stats']})
        if pack:a.pack()
        print(slug,project['metrics']['counts'],project['archive_stats'],flush=True)
    catalog['schema_version']=2
    catalog['snapshot_id']=digest(dumps(catalog['projects']).encode())[:20]
    (ROOT/'data/catalog.json.gz').write_bytes(gzip.compress(dumps(catalog).encode(),mtime=0))
    (ROOT/'data/import-audit.json').write_text(json.dumps(audits,indent=2)+'\n')
    return catalog

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--sources',type=Path,required=True);p.add_argument('--recovered',type=Path,required=True);p.add_argument('--no-pack',action='store_true');args=p.parse_args()
    main(args.sources,args.recovered,not args.no_pack)
