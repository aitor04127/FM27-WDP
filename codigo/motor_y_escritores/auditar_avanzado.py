"""Experimental offline audit, no writes to game or WDP installation."""
import argparse, collections, datetime as dt, json
from pathlib import Path
from comparar import SAVES
from extraer_temporada import read_save, unique, sha, verify_motor, prepare, METRICS
from motor_equilibrio import run as legacy, stats
from motor_avanzado import run as advanced

def medical_audit(old, cur):
    start,end=map(dt.date.fromisoformat,(old['game_date'],cur['game_date']))
    players=unique(cur['players']); by_reader=collections.defaultdict(list)
    for p in players.values(): by_reader[p['reader']].append(p['uid'])
    lookup={r:ids[0] for r,ids in by_reader.items() if len(ids)==1}
    counts=collections.Counter(); dates=collections.defaultdict(set); typed=set(); uncertain=set()
    for i in cur['injuries']:
        kind=i.get('kind'); u=lookup.get(i['reader']); counts['records_total']+=1
        if u is None: counts['unmatched_records']+=1
        if kind=='TYPED':
            counts['typed_expected_return_records']+=1
            if u is not None: typed.add(u)
            continue
        if kind!='HISTORY':counts['unknown_kind']+=1;continue
        counts['history_records']+=1
        try: when=dt.date.fromisoformat(i['date'])
        except (ValueError,TypeError):
            counts['history_missing_or_invalid_date']+=1
            if u is not None:uncertain.add(u)
            continue
        if not start<=when<=end: continue
        counts['history_in_interval']+=1
        sev=i.get('severity');counts['history_interval_'+str(sev)]+=1
        if u is None:continue
        if sev=='MAJOR':dates[u].add(when)
        elif sev not in ('SLIGHT','MINOR','MODERATE'):uncertain.add(u)
    oldplayers=unique(old['players']); examples=[]
    for u,ds in sorted(dates.items(),key=lambda z:(-len(z[1]),z[0])):
        p=players[u];a=oldplayers.get(u)
        if a and a['birth']==p['birth'] and len(examples)<15:
            examples.append(dict(uid=u,name=p['name'],major_distinct_dates=len(ds),start_ca=a['ca'],end_ca=p['ca'],start_pa=a['pa'],end_pa=p['pa'],typed_record_present=u in typed,medical_duration_verified=False))
    return dict(counts=dict(counts),players_with_major_history=len(dates),players_with_multiple_major_dates=sum(len(ds)>=2 for ds in dates.values()),players_with_typed_records=len(typed),players_with_uncertain_history=len(uncertain),examples=examples,duration_verified=False,recovery_verified=False,medical_penalties_authorized=False)

def enrich(data,old,cur):
    a,b=unique(old['players']),unique(cur['players']); rows=[]
    for x in data['rows']:
        y=dict(x); uid=x['uid']; before=a.get(uid); after=b.get(uid)
        if before and after and before['birth']==after['birth']==x['birth']:
            y.update(start_pa=before['pa'],baseline_pa_verified=True)
        # Advanced fields are available from the reader but season attribution and
        # build warning still need verification. Do not silently turn on their weights.
        y['advanced_verified']=False
        rows.append(y)
    return dict(data,rows=rows)

def preview(old,cur):
    data,_,report=prepare(old,cur); enriched=enrich(data,old,cur)
    prev=legacy(data); new=advanced(enriched)
    p={x['uid']:x for x in prev['rows'] if x['status']=='preview_only'}
    q={x['uid']:x for x in new['rows'] if x['status']=='preview_only'}
    common=sorted(p.keys()&q.keys()); changed=[u for u in common if any(p[u][k]!=q[u][k] for k in ('delta_pa','delta_ca'))]
    coverage={key:dict(non_null=sum(x.get('advanced',{}).get(key) is not None for x in enriched['rows']),zero=sum(x.get('advanced',{}).get(key)==0 for x in enriched['rows'])) for key in METRICS}
    return dict(start=old['game_date'],end=cur['game_date'],baseline=old['sha'],checkpoint=cur['sha'],extraction=report,legacy_evaluated=len(p),advanced_evaluated=len(q),common=len(common),legacy_common=stats([p[u] for u in common]),advanced_common=stats([q[u] for u in common]),changed_proposals=len(changed),examples=[dict(uid=u,name=q[u]['name'],legacy_pa=p[u]['delta_pa'],advanced_pa=q[u]['delta_pa'],legacy_ca=p[u]['delta_ca'],advanced_ca=q[u]['delta_ca'],reasons=q[u]['reasons']) for u in changed[:20]],initial_pa_available=sum(x.get('baseline_pa_verified') is True for x in enriched['rows']),expectation_available=sum(x.get('potential_residual') is not None for x in q.values()),advanced_field_coverage=coverage,advanced_weights_enabled=False,medical=medical_audit(old,cur),write_authorized=False)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder',type=Path);args=p.parse_args();verify_motor()
    paths=[args.folder/n for n,_,_,_ in SAVES]
    for path,(_,h,_,_) in zip(paths,SAVES):
        if not path.is_file() or sha(path)!=h:raise ValueError('Falta referencia exacta o SHA distinto: '+path.name)
    states=[]
    for i,(path,(_,h,date,count)) in enumerate(zip(paths,SAVES)):
        s=read_save(path,i==2)
        if (s['sha'],s['game_date'],len(s['players']))!=(h,date,count):raise ValueError('Referencia incompatible: '+path.name)
        states.append(s)
    print('Evaluando motor anterior y avanzado sin escrituras...',flush=True)
    result=dict(schema=1,tool='WDP 0.9.53 audit experimental',write_authorized=False,native_save_identity_verified=False,season_closure_verified=False,reports=[preview(old,states[2]) for old in states[:2]],limitations=['Build warning retained; no field-level in-game validation.','No verified injury duration or post-return performance.','No actual medical penalty from this report.','Advanced metric weights disabled until attribution and coverage verified.','Prior comparable season history not available.','Original extraction gates unchanged; no expansion of population yet.'])
    for path,(_,h,_,_) in zip(paths,SAVES):
        if sha(path)!=h:raise ValueError('Un guardado cambio durante el analisis')
    out=Path(__file__).resolve().parent/('auditoria_avanzada_'+dt.datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json')
    with out.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)
    print('Informe creado:',out,flush=True)
if __name__=='__main__':main()
