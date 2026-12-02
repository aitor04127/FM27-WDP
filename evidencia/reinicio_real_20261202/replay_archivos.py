"""Offline replay with real save bytes and reconstructed (not live) snapshots.
The SQLite registry is disposable; the saves are read only. No installation.
"""
import argparse
import datetime as dt
import json
from pathlib import Path
import tempfile
from contextlib import closing
from lectura_guardado import decode
from identificar_guardado import match_registry
from alta_carrera import enroll
from registro import create, sha_file, BUILD


def reconstructed(d):
    date=dt.datetime.strptime(str(d['date']), '%Y%m%d').date()
    players=[]
    for r in d['rows']:
        birth=dt.datetime.strptime(str(r['birth']), '%Y%m%d').date()
        players.append(dict(uid=r['uid'],name=r['name'],fullName=None,dateOfBirth=dict(year=birth.year,month=birth.month,day=birth.day),age=date.year-birth.year-((date.month,date.day)<(birth.month,birth.day)),clubUid=None,nationUid=None,positions=[],contractExpires=None,currentAbility=r['ca'],potentialAbility=r['pa']))
    return dict(schema=1,build=BUILD,game_date=d['date'],saves_loaded=1,players=players)


def run(paths):
    paths=[p.resolve() for p in paths]
    if len(set(paths))!=4:raise ValueError('Require four distinct paths')
    decoded={p:decode(p) for p in paths}
    a,b,c,d=paths
    snap=reconstructed(decoded[a]);fork=reconstructed(decoded[c])
    def scan(_):
        out={}
        for p in selected:
            h,_=sha_file(p);out.setdefault(h,[]).append(p)
        return out
    def read_header(p):return decoded[p]['date']
    def gate(state):return match_registry(reg,None,lambda:state,decode_file=lambda p:decoded[p],read_header=read_header,scan=scan)
    with tempfile.TemporaryDirectory() as td, closing(create(Path(td)/'replay.sqlite3')) as reg:
        root=enroll(reg,decoded[a],snap,snap,label='Disposable replay',confirmed=True)
        selected=paths
        ambiguous=gate(snap)
        selected=[a,c,d]
        exact=gate(snap)
        try:enroll(reg,decoded[b],snap,snap,parent=root['checkpoint'],confirmed=True)
        except ValueError as exc:duplicate=str(exc)
        else:raise ValueError('Expected same-population hold')
        child=enroll(reg,decoded[c],fork,fork,parent=root['checkpoint'],confirmed=True)
        records=reg.execute('select count(*) from checkpoint').fetchone()[0]
        enabled=reg.execute('select sum(enabled) from career').fetchone()[0]
        conditions=dict(ambiguous_same_population=ambiguous['status']=='AMBIGUOUS_SAVED_POPULATION' and ambiguous['disk_identity_relation']=='SHARED_CANDIDATE_WORD',no_automatic_checkpoint='checkpoint' not in ambiguous,independent_save_excluded=any(x['sha']==decoded[d]['sha'] and x['contradictions']>0 for x in ambiguous['exclusions']),exact_candidate=exact['status']=='REGISTERED_POPULATION_CANDIDATE' and exact['checkpoint']==root['checkpoint'],duplicate_blocked='poblacional' in duplicate,explicit_child_keeps_uuid=child['career']==root['career'],only_two_registered=records==2,disabled=enabled==0,no_write=not any(x['write_authorized'] for x in (root,child,ambiguous,exact)))
        if not all(conditions.values()):raise ValueError(str(conditions))
    if any(sha_file(p)[0]!=decoded[p]['sha'] for p in paths):raise ValueError('File changed')
    return dict(status='PASS_OFFLINE_REPLAY_NOT_LIVE',criteria=conditions,root=root,child=child,ambiguous=ambiguous,exact=exact,duplicate=duplicate,reconstructed_snapshot=True,temporary_registry=True,write_authorized=False,game_writes=0)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('saves',type=Path,nargs=4);parser.add_argument('output',type=Path)
    args=parser.parse_args()
    if args.output.exists() or args.output.suffix.lower()!='.json':parser.error('New JSON required')
    report=run(args.saves)
    with args.output.open('x',encoding='utf-8') as f:json.dump(report,f,indent=2,ensure_ascii=False,allow_nan=False)
    print(report['status'],report['criteria'])
