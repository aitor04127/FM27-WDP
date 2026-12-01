"""WDP 0.9.55: compare alternative weighting rules offline; no authorization."""
import argparse, collections, datetime as dt, json, statistics
from pathlib import Path
from comparar import SAVES
from extraer_temporada import read_save, sha, verify_motor, prepare
from auditar_avanzado import enrich
from motor_avanzado import enhanced, evaluate, METRICS
from motor_inteligencia import benchmark
from motor_comparativo import role, valid
from motor_equilibrio import stats

MODES=('control','blend_054','blend_half','centered_bounded')

def bounded(base, percentiles, weights):
    # Neutral advanced evidence (50th percentile) adds zero; a metric does not
    # automatically erase strong basic evidence. Limit maximum adjustment.
    correction=sum(weights.get(k,0)*(v-50) for k,v in percentiles.items())
    return min(100,max(0,base+max(-8,min(8,correction))))

def sign(n):return 'up' if n>0 else 'down' if n<0 else 'same'

def audit(data):
    groups=collections.defaultdict(list); comps=collections.defaultdict(list)
    rows=data['rows']
    if len({x['uid'] for x in rows})!=len(rows):raise ValueError('duplicate uid')
    eligible=[dict(x,advanced_verified=True) for x in rows if valid(x) and 14<=x['age_start']<=65]
    for x in eligible:
        groups[x['competition'],role(x['position'])].append(x);comps[x['competition']].append(x)
    results={m:[] for m in MODES}; examples=[]
    for x in eligible:
        if len(comps[x['competition']])<40:continue
        g=groups[x['competition'],role(x['position'])];b=benchmark(x,g)
        if not b:continue
        e=enhanced(x,g,b);control=enhanced(dict(x,advanced_verified=False),g,b)
        strength=statistics.median(p['start_ca'] for p in comps[x['competition']] if p['uid']!=x['uid'])
        base=b['performance_percentile']; full=e['performance_percentile']; pp=e['advanced_percentiles']; w=METRICS.get(role(x['position']),{})
        variants={'control':control,'blend_054':e,'blend_half':dict(e,performance_percentile=(base+full)/2),'centered_bounded':dict(e,performance_percentile=bounded(base,pp,w))}
        decisions={m:evaluate(x,v,strength) for m,v in variants.items()}
        for m,d in decisions.items():results[m].append(dict(uid=x['uid'],role=role(x['position']),**d))
        if len({(d['delta_pa'],d['delta_ca']) for d in decisions.values()})>1:
            examples.append(dict(uid=x['uid'],name=x.get('name'),role=role(x['position']),rating=x['league_rating'],residual=b['residual'],rating_percentile=b['rating_percentile'],percentiles=pp,advanced_weight=e['advanced_weight'],scores={m:round(v['performance_percentile'],3) for m,v in variants.items()},proposals={m:{k:d[k] for k in ('delta_pa','delta_ca','reasons')} for m,d in decisions.items()},write_authorized=False))
    def compare(m):
        trans=collections.Counter(); by=collections.defaultdict(collections.Counter); changes=0
        for a,b in zip(results['control'],results[m]):
            assert a['uid']==b['uid']; t=sign(a['delta_pa'])+'->'+sign(b['delta_pa']);trans[t]+=1;by[a['role']][t]+=1
            changes+=any(a[k]!=b[k] for k in ('delta_pa','delta_ca'))
        return dict(metrics=stats(results[m]),changed=changes,pa_transitions=dict(trans),by_role={r:dict(c) for r,c in by.items()})
    # Diverse examples, not just largest removals of increases.
    buckets=collections.defaultdict(list)
    for x in examples:
        p=x['proposals']; k=(sign(p['control']['delta_pa']),sign(p['centered_bounded']['delta_pa']),sign(p['blend_054']['delta_pa']))
        buckets[k].append(x)
    selected=[]
    for k,items in sorted(buckets.items()):selected.extend(sorted(items,key=lambda x:(-max(abs(v['delta_pa']-x['proposals']['control']['delta_pa']) for v in x['proposals'].values()),x['uid']))[:8])
    return dict(status='COUNTERFACTUAL_NOT_VERIFIED',evaluated=len(results['control']),variants={m:compare(m) for m in MODES},examples=selected,write_authorized=False)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder',type=Path);args=p.parse_args();verify_motor()
    paths=[args.folder/n for n,_,_,_ in SAVES]
    for path,(_,h,_,_) in zip(paths,SAVES):
        if not path.is_file() or sha(path)!=h:raise ValueError('Referencia incorrecta: '+path.name)
    old=read_save(paths[0],False);cur=read_save(paths[2],True)
    for state,ref in [(old,SAVES[0]),(cur,SAVES[2])]:
        if (state['sha'],state['game_date'],len(state['players']))!=(ref[1],ref[2],ref[3]):raise ValueError('Estado incompatible')
    data,_,report=prepare(old,cur);data=enrich(data,old,cur)
    print('Comparando cuatro ponderaciones experimentales...',flush=True); result=audit(data)
    for path,(_,h,_,_) in zip(paths,SAVES):
        if sha(path)!=h:raise ValueError('Guardado modificado durante lectura')
    out=Path(__file__).resolve().parent/('calibracion_'+dt.datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json')
    with out.open('x',encoding='utf-8') as f:json.dump(dict(schema=1,tool='WDP 0.9.55 calibracion',extraction=report,experiment=result,write_authorized=False,native_save_identity_verified=False,season_closure_verified=False,limitations=['Counterfactual only; metric attribution and build warning unresolved.','No medical or historical evidence newly enabled.','Same extraction gates.']),f,ensure_ascii=False,indent=2,allow_nan=False)
    print('Informe creado:',out,flush=True)
if __name__=='__main__':main()
