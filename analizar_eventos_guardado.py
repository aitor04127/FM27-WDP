"""Summarize optional read-only save/load diagnostics. Never authorizes writes."""
import argparse, hashlib, json, re
from pathlib import Path, PureWindowsPath
FLAGS={'native_save_identity_verified':False,'native_lineage_verified':False,'write_authorized':False,'game_writes':0}
KINDS={'OBSERVER_ATTACHED','OBSERVER_BLOCKED','LOAD_REQUEST','SAVE_REQUEST','LOAD_COMPLETED_EVENT','SAVE_COMPLETED_EVENT','EVENT_READ_FAILED'}

def name_hash(name):
    n=PureWindowsPath(name).name
    if len(n)<=3 or not n.lower().endswith('.fm'):raise ValueError('Expected .fm name')
    return hashlib.sha256(n.lower().encode()).hexdigest()

EXTENSION_HASH=hashlib.sha256(b'.fm').hexdigest()

def hashes(row,kind=None):
    d=row['detail'];fields=d.get('fields',[])
    if d.get('status')!='RECORD_OBSERVED' or not isinstance(fields,list):return set()
    result=set()
    for f in fields:
        v=f.get('value',{}).get('evidence',{})
        if v.get('kind') in ('fm_name_hash','fm_candidate_name_hash') and (kind is None or v.get('kind')==kind) and re.fullmatch('[0-9a-f]{64}',v.get('sha256','')) and v['sha256']!=EXTENSION_HASH:result.add(v['sha256'])
    return result

def extension_only(row):
    fields=row['detail'].get('fields',[])
    if not isinstance(fields,list):return False
    return any(v.get('kind')=='fm_extension_only' or (v.get('kind')=='fm_name_hash' and v.get('sha256')==EXTENSION_HASH)
               for v in (f.get('value',{}).get('evidence',{}) for f in fields))

def _completion(row, op):
    return row['kind']==op+'_COMPLETED_EVENT' and row['detail'].get('id')==(10 if op=='LOAD' else 15)

def _mirror(first, second):
    # Only collapse adjacent mirror notifications: exact timestamp, ID and
    # payload, one from each known handler. No time tolerance or inference
    # across requests. This is diagnostic grouping, not native proof.
    a,b=first['detail'],second['detail']
    return (first['kind']==second['kind'] and first['utc']==second['utc']
            and {a.get('source'),b.get('source')}=={'load_handler','save_handler'}
            and 'value' in a and 'value' in b
            and {k:v for k,v in a.items() if k!='source'}=={k:v for k,v in b.items() if k!='source'})

def analyze(rows,expected):
    if not rows:raise ValueError('No diagnostic events')
    groups={}
    for r in rows:
        if r.get('schema')!=1 or any(type(r.get(k)) is not type(v) or r[k]!=v for k,v in FLAGS.items()):raise ValueError('Unexpected authorization/schema')
        if r.get('kind') not in KINDS or not isinstance(r.get('detail'),dict) or not re.fullmatch('[0-9a-f]{32}',r.get('run','')):raise ValueError('Invalid event')
        if type(r.get('pid')) is not int or r['pid']<=0 or type(r.get('seq')) is not int or type(r.get('utc')) is not int:raise ValueError('Invalid event ordering')
        g=groups.setdefault(r['run'],[])
        if r['seq']!=len(g)+1 or (g and (r['pid']!=g[-1]['pid'] or r['utc']<g[-1]['utc'])):raise ValueError('Inconsistent event stream')
        g.append(r)
    g=list(groups.values())[-1];status='OBSERVATION_INCOMPLETE';matched=[];pos=1
    operations=[];mirrors=0
    if g[0]['kind']=='OBSERVER_BLOCKED':status='OBSERVER_BLOCKED'
    elif g[0]['kind']!='OBSERVER_ATTACHED' or g[0]['detail'].get('hooks')!=4:raise ValueError('Attachment not demonstrated')
    else:
        for op,name in expected:
            request=op+'_REQUEST';wanted=name_hash(name)
            if pos>=len(g) or g[pos]['kind']!=request:break
            req=g[pos];observed=hashes(req);pos+=1
            if pos>=len(g) or not _completion(g[pos],op):break
            done=g[pos];pos+=1;notifications=[done['seq']]
            if pos<len(g) and _mirror(done,g[pos]):
                notifications.append(g[pos]['seq']);pos+=1;mirrors+=1
            exact=observed=={wanted}
            if exact:matched.append(op)
            operations.append(dict(operation=op,request_seq=req['seq'],completion_seqs=notifications,
                duration_ms=done['utc']-req['utc'],expected_name_hash=wanted,observed_name_hashes=sorted(observed),
                name_match=exact,extension_only_observed=extension_only(req),
                literal_filename_hashes=sorted(hashes(req,'fm_name_hash')),candidate_filename_hashes=sorted(hashes(req,'fm_candidate_name_hash'))))
        if len(operations)==len(expected) and pos==len(g):
            if len(matched)==len(expected):
                status=('EXPECTED_CANDIDATE_SEQUENCE_OBSERVED' if any(op['candidate_filename_hashes'] for op in operations) else 'EXPECTED_EVENT_SEQUENCE_OBSERVED')
            else:status='OPERATION_SEQUENCE_OBSERVED_IDENTITY_UNRESOLVED'
    # matched_steps is retained for existing consumers, with a stricter prefix
    # meaning: do not claim a later match if an earlier operation was unresolved.
    prefix=[]
    for op in operations:
        if not op['name_match']:break
        prefix.append(op['operation'])
    return dict(status=status,run=g[0]['run'],pid=g[0]['pid'],event_count=len(g),matched_steps=prefix,
                operations=operations,mirror_notifications=mirrors,**FLAGS)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('log',type=Path);p.add_argument('--first',default='WDP_MODO_A.fm');p.add_argument('--copy',default='WDP_DIAG_EVENTOS_A.fm');p.add_argument('--second',default='WDP_MODO_B.fm');a=p.parse_args()
    rows=[json.loads(line) for line in a.log.read_text(encoding='utf-8-sig').splitlines() if line.strip()]
    print(json.dumps(analyze(rows,[('LOAD',a.first),('SAVE',a.copy),('LOAD',a.second)]),indent=2))
if __name__=='__main__':main()
