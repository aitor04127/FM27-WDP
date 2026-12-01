"""Summarize optional read-only save/load diagnostics. Never authorizes writes."""
import argparse, hashlib, json, re
from pathlib import Path, PureWindowsPath
FLAGS={'native_save_identity_verified':False,'native_lineage_verified':False,'write_authorized':False,'game_writes':0}
KINDS={'OBSERVER_ATTACHED','OBSERVER_BLOCKED','LOAD_REQUEST','SAVE_REQUEST','LOAD_COMPLETED_EVENT','SAVE_COMPLETED_EVENT','EVENT_READ_FAILED'}

def name_hash(name):
    n=PureWindowsPath(name).name
    if not n.lower().endswith('.fm'):raise ValueError('Expected .fm name')
    return hashlib.sha256(n.lower().encode()).hexdigest()

def hashes(row):
    d=row['detail'];fields=d.get('fields',[])
    if d.get('status')!='RECORD_OBSERVED' or not isinstance(fields,list):return set()
    result=set()
    for f in fields:
        v=f.get('value',{}).get('evidence',{})
        if v.get('kind')=='fm_name_hash' and re.fullmatch('[0-9a-f]{64}',v.get('sha256','')):result.add(v['sha256'])
    return result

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
    if g[0]['kind']=='OBSERVER_BLOCKED':status='OBSERVER_BLOCKED'
    elif g[0]['kind']!='OBSERVER_ATTACHED' or g[0]['detail'].get('hooks')!=4:raise ValueError('Attachment not demonstrated')
    else:
        for op,name in expected:
            request=op+'_REQUEST';complete=op+'_COMPLETED_EVENT';wanted=name_hash(name)
            if pos>=len(g) or g[pos]['kind']!=request:break
            if hashes(g[pos])!={wanted}:break
            pos+=1
            if pos>=len(g) or g[pos]['kind']!=complete or g[pos]['detail'].get('id')!=(10 if op=='LOAD' else 15):break
            matched.append(op);pos+=1
        if len(matched)==len(expected) and pos==len(g):status='EXPECTED_EVENT_SEQUENCE_OBSERVED'
    return dict(status=status,run=g[0]['run'],pid=g[0]['pid'],event_count=len(g),matched_steps=matched,**FLAGS)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('log',type=Path);p.add_argument('--first',default='WDP_MODO_A.fm');p.add_argument('--copy',default='WDP_DIAG_EVENTOS_A.fm');p.add_argument('--second',default='WDP_MODO_B.fm');a=p.parse_args()
    rows=[json.loads(line) for line in a.log.read_text(encoding='utf-8-sig').splitlines() if line.strip()]
    print(json.dumps(analyze(rows,[('LOAD',a.first),('SAVE',a.copy),('LOAD',a.second)]),indent=2))
if __name__=='__main__':main()
