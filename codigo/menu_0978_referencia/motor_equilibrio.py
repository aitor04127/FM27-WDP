"""0.9.27: conservative, read-only sporting preview. Never authorizes writes."""
import collections, json, statistics, math
from pathlib import Path
from motor_inteligencia import benchmark, decide as previous_decide, finish, inactivity
from motor_comparativo import valid,role
ROOT=Path(__file__).parent

def history(x):
    out=[]
    for i,o in enumerate(x.get('prior_comparable',[])[:2]):
        if o.get('season')!=x.get('season',2028)-i-1 or o.get('verified') is not True:break
        if not all(isinstance(o.get(k),(float,int)) and math.isfinite(o[k]) for k in ('percentile','residual','minutes')):break
        out.append(o)
    return out

def decide(x,b,strength):
    r=b['residual']; pc=b['performance_percentile']; rp=b['rating_percentile']; age=x['age_start']
    part=min(1,x['league_matches']/30,x['league_minutes']/2400)
    natural=x['ca']-x['start_ca']; prior=history(x)
    prev_bad=[]
    for o in prior:
        if o['percentile']<=20 and o['residual']<=-.18 and o['minutes']>=1800:prev_bad.append(o)
        else:break
    prior_good=bool(prior and prior[0]['percentile']>=90 and prior[0]['residual']>=.25 and prior[0]['minutes']>=1800)
    base=previous_decide(dict(x,prior_comparable=prior),b,strength)
    pa=max(0,base['delta_pa']); ca=max(0,base['delta_ca']); reasons=[s for s in base['reasons'] if 'inferior' not in s and 'bajo rendimiento' not in s]
    exceptional=pa>8
    # An isolated strong season may correct PA; modest relative performance alone is not enough.
    if pa and not exceptional:
        if part<.75 or r<.18 or pc<80 or rp<75 or (b['age_range']>4 and (r<.25 or pc<90)):
            pa=0;reasons.append('subida aplazada por evidencia insuficiente')
        elif not prior_good:
            pa=min(pa,4 if pc>=95 and r>=.30 else 3)
    # Confidence gates for both directions: the comparison is based on actual rated minutes.
    reliable=(part>=.75 and b['peer_count']>=12 and b.get('effective_peers',0)>=10)
    broad=b['age_range']>4 or b['ca_range']>20
    bad=reliable and pc<=15 and rp<=15 and r<=-.18
    severe=reliable and pc<=5 and rp<=8 and r<=-.25
    disastrous=reliable and pc<=3 and rp<=5 and r<=-.35 and part>=.90
    if broad:bad=severe;disastrous=False
    repeat=reliable and bool(prev_bad) and pc<=20 and rp<=20 and r<=-.18 and (not broad or severe)
    if not x['major_injury'] and (bad or repeat):
        # One very poor season can justify PA correction; multiple confirmed seasons strengthen it.
        loss=3 if disastrous else 2 if severe else 1
        if repeat:loss=max(loss,2+len(prev_bad))
        if repeat and severe:loss=max(loss,3+len(prev_bad))
        if not repeat and (age<19 or natural>=6 or age>=32):loss=max(0,loss-1)
        if not repeat and prior_good:loss=max(0,loss-1)
        pa=-min(5,loss)
        desired=3 if disastrous or (repeat and severe) else 2 if severe or repeat else 1
        ca=-max(0,desired-max(0,-natural))
        if age<19 and not repeat and not disastrous:ca=max(ca,-1)
        reasons.append('rendimiento deficiente reiterado' if repeat else 'rendimiento claramente inferior en una temporada')
        if loss==0:reasons.append('PA protegido por edad, desarrollo natural o evidencia previa favorable')
        if ca==0:reasons.append('CA: descenso natural ya cubre la correccion')
    elif x['major_injury'] and r<0:
        pa=ca=0;reasons.append('sin penalizacion por lesion mayor registrada')
    return finish(x,ca,pa,reasons,20 if exceptional else 8)

def run(data):
    rows=data['rows']
    if len({x['uid'] for x in rows})!=len(rows):raise ValueError('duplicate uid')
    groups=collections.defaultdict(list); comps=collections.defaultdict(list)
    for x in rows:
        if valid(x):groups[x['competition'],role(x['position'])].append(x);comps[x['competition']].append(x)
    out=[]
    for x in rows:
        y=dict(x,status='held_insufficient_comparison',write_authorized=False)
        if valid(x) and len(comps[x['competition']])>=40:
            b=benchmark(x,groups[x['competition'],role(x['position'])])
            if b:
                strength=statistics.median(p['start_ca'] for p in comps[x['competition']] if p['uid']!=x['uid'])
                y.update(b,**decide(x,b,strength),status='preview_only',strength_proxy=strength)
        out.append(y)
    # No extra changes for incomplete coverage; preserve v0.9.26 inactivity module.
    return dict(rows=out,inactivity=[x|inactivity(x) for x in data['inactivity_candidates']])

def stats(a):
    return {k:dict(distribution={s:sum((x[k]>0 if s=='up' else x[k]<0 if s=='down' else x[k]==0) for x in a) for s in ('up','same','down')},net=sum(x[k] for x in a),mean=round(sum(x[k] for x in a)/len(a),5) if a else None) for k in ('delta_ca','delta_pa')}

def report(new,old):
    a=[x for x in new['rows'] if x['status']=='preview_only']; b=[x for x in old['rows'] if x['status']=='preview_only']
    assert {x['uid'] for x in a}=={x['uid'] for x in b}
    cohorts={}
    for lo,hi in [(14,18),(19,23),(24,28),(29,33),(34,65)]:
        cohort=[x for x in a if lo<=x['age_start']<=hi];cohorts[f'{lo}-{hi}']={'count':len(cohort),**stats(cohort)}
    # Monitoring only, never modifies individuals to hit quotas.
    return dict(evaluated=len(a),held=len(new['rows'])-len(a),old=stats(b),new=stats(a),age_cohorts=cohorts,pa180_before=sum(x['pa']>=180 for x in a),pa180_after=sum(x['new_pa']>=180 for x in a),inactivity_candidates=len(new['inactivity']),inactivity_held=sum(x['status']=='held_inactivity_unverified' for x in new['inactivity']),write_authorized=False,season_closure_verified=False,long_term_validated=False)

if __name__=='__main__':
    data=json.loads((ROOT/'entrada_2028.json').read_text(encoding='utf-8'));old=json.loads((ROOT/'referencia_v0926.json').read_text(encoding='utf-8'));out=run(data);r=report(out,old)
    for name,value in [('resultados_2028.json',out),('informe_2028.json',r)]: (ROOT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(r,ensure_ascii=False,indent=2))
