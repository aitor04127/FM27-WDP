"""Audit resident capture and save/reload continuity; never select a native parent.
Persistent-only is the default. Optional ZIP replay is isolated in a temporary DB.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path
from auditar_ascendencia_observada import audit, DEFAULT_FOLDER
from diagnostico_sesion import encoded
from registro import hex_valid
from registro_observado import local_observation_folder, FLAGS as RECEIPT_FLAGS
from identidad_carrera import FLAGS


def validated_receipts(graph, since=0):
    """Validate provenance without depending on a production anchor."""
    receipts=[];cursors={};invalid=0
    for item in graph['capture_receipts']:
        try:
            r=item['receipt'];sha=hex_valid(r['sha']);digest=hex_valid(r['profile_digest'])
            if item['sha']!=sha or item['digest']!=hashlib.sha256(encoded(r)).hexdigest():raise ValueError('Digest')
            if type(r['schema']) is not int or r['schema']!=1 or r['scope']!='observed_capture_provenance_only' or any(type(r.get(k)) is not type(v) or r[k]!=v for k,v in RECEIPT_FLAGS.items()):raise ValueError('Scope')
            if r['origin'] not in ('MENU_MULTIFACTOR_READ_ONLY','CLI_MULTIFACTOR_READ_ONLY') or r['operation'] not in ('LOAD','SAVE'):raise ValueError('Origin')
            if any(type(r[k]) is not int or r[k]<=0 for k in ('pid','loads','seq','request_seq','captured_utc')) or not r['request_seq']<r['seq']<512:raise ValueError('Cursor')
            if not isinstance(r['run'],str) or not re.fullmatch('[0-9a-f]{32}',r['run']) or not isinstance(r['nonce'],str) or len(r['nonce'])!=32:raise ValueError('Session')
            if not any(p['sha']==sha and p['digest']==digest and p['first_utc']<=r['captured_utc']<=p['last_utc'] for p in graph['context_references']):raise ValueError('Profile')
            key=(r['run'],r['seq']);cursors.setdefault(key,set()).add((sha,r['operation'],r['pid'],r['nonce'],r['loads'],r['request_seq'],digest))
            if r['origin']=='MENU_MULTIFACTOR_READ_ONLY' and r['captured_utc']>=since:receipts.append(r)
        except (ValueError,TypeError,KeyError,AttributeError):invalid+=1
    return receipts, invalid, any(len(v)!=1 for v in cursors.values())


def assess(graph, source, destination=None, since=0):
    source=hex_valid(source)
    destination=hex_valid(destination) if destination is not None else None
    if source==destination:raise ValueError('Origen y destino deben ser distintos')
    if type(since) is not int or since<0:raise ValueError('Fecha inicial invalida')
    base=dict(schema=1,scope='resident_continuity_advisory_only',source=source,destination=destination,**FLAGS)
    components={sha:c for c in graph['components'] for sha in c['files']}
    component=components.get(source)
    if not component or component['issues'] or not component['career_candidate']:
        return dict(base,status='SOURCE_NOT_ANCHORED_OR_CONFLICT',checks={})
    career=component['career_candidate']
    receipts,invalid,conflict=validated_receipts(graph,since)
    if invalid or conflict:return dict(base,status='BLOCKED_RECEIPT_CONFLICT',checks={},invalid_receipts=invalid)
    loads=[r for r in receipts if r['sha']==source and r['operation']=='LOAD']
    checks=dict(source_automatic_load=bool(loads),destination_automatic_save=False,observed_parent=False,reload_after_restart=False)
    if destination is None:return dict(base,status='SOURCE_AUTOMATIC_LOAD_CORROBORATED' if loads else 'SOURCE_AUTOMATIC_LOAD_MISSING',career_candidate=career,checks=checks)
    saves=[r for r in receipts if r['sha']==destination and r['operation']=='SAVE']
    checks['destination_automatic_save']=bool(saves)
    if components.get(destination) is not component or component['parent_candidates'].get(destination)!=[source]:
        return dict(base,status='DESTINATION_PARENT_NOT_CORROBORATED',career_candidate=career,checks=checks)
    for load in loads:
        for save in saves:
            if (load['run'],load['pid'],load['nonce'],load['loads'])!=(save['run'],save['pid'],save['nonce'],save['loads']):continue
            if load['seq']+1!=save['request_seq'] or load['captured_utc']>save['captured_utc']:continue
            if not any(e['source']==source and e['destination']==destination and e['run']==save['run'] and e['seq']==save['seq'] for e in graph['edge_evidence']):continue
            checks['observed_parent']=True
            for reload in receipts:
                if reload['sha']==destination and reload['operation']=='LOAD' and reload['run']!=save['run'] and reload['nonce']!=save['nonce'] and reload['pid']!=save['pid'] and reload['captured_utc']>save['captured_utc'] and reload['profile_digest']==save['profile_digest']:
                    checks['reload_after_restart']=True
                    return dict(base,status='RESIDENT_TRANSITION_AND_RESTART_CORROBORATED_ONLY',career_candidate=career,checks=checks,events=[load,save,reload])
    return dict(base,status='RESIDENT_SAVE_CORROBORATED_ONLY' if checks['observed_parent'] else 'RESIDENT_SAVE_NOT_CORROBORATED',career_candidate=career,checks=checks)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--folder',type=Path,default=DEFAULT_FOLDER)
    p.add_argument('--observations',type=Path,default=None)
    p.add_argument('--source',required=True);p.add_argument('--destination');p.add_argument('--since',type=int,default=0)
    p.add_argument('--replay-zip',action='store_true',help='Temporary replay only, never modify the original database')
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();report=audit(a.folder,[],a.observations or local_observation_folder(),persistent_only=not a.replay_zip)
    result=assess(report['graph'],a.source,a.destination,a.since)
    result['sources']=report['sources']
    with a.output.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2)
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
