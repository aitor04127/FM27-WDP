"""WDP 0.9.25: comparative offline experiment. Never writes to FM or history."""
import json, math, statistics, collections, pathlib, sys
from pathlib import Path
ROOT=Path(__file__).parent
def role(p):
    return {'DL':'FB','DR':'FB','WBL':'FB','WBR':'FB','AML':'WIDE','AMR':'WIDE','ML':'WIDE','MR':'WIDE'}.get(p,p)
def valid(x):
    return (x['competition'] is not None and x['start_ca'] is not None and 1<=x['ca']<=x['pa']<=200
            and 1<=x['start_ca']<=200 and 14<=x['age']<=65 and x['league_matches']>=15
            and x['league_minutes']>=900 and x['league_matches']<=x['fixture_count']
            and x['league_rating'] is not None and 1<=x['league_rating']<=10)
def benchmark(x, peers):
    # Local same-role comparison; nearby starting CA counts more. Excludes self.
    a=[p for p in peers if p['uid']!=x['uid']]
    if len(a)<8:return None
    w=[math.exp(-abs(p['start_ca']-x['start_ca'])/15) for p in a]
    if sum(w)<3:return None
    return sum(p['league_rating']*v for p,v in zip(a,w))/sum(w)
def decide(x, expected, strength):
    r=x['league_rating']-expected
    part=min(1,x['league_matches']/30,x['league_minutes']/2400)
    age=x['age']-(3 if x['position']=='GK' and x['age']>=25 else 0)
    prev=x['prior_relative']
    reliable_prev=(prev is not None and x['prior_matches']>=25 and x['prior_minutes']>=1800)
    strong=part>=.75 and reliable_prev and prev>=.20 and r>=.25
    weak=part>=.75 and reliable_prev and prev<=-.15 and r<=-.22
    # Absolute proxy is not a reputation: use cautiously for upward magnitude only.
    scale=1 if strength>=125 else .85 if strength>=90 else .7
    pa=0;ca=0; reasons=[]
    if r>=.15 and part>=.65:
        raw=1 if r<.25 else 2 if r<.38 else 3 if r<.50 else 4
        if age<=24: factor=1
        elif age<=27: factor=.75
        elif age<=30: factor=.5
        elif age<=33 and strong: factor=.5
        else: factor=0
        cap=1 if x['pa']>=190 else 2 if x['pa']>=180 else 6
        pa=min(cap,math.floor((raw+(2 if strong else 0))*factor*scale*part+.5))
        if pa:reasons.append('rendimiento superior a pares de competicion')
        if strong:reasons.append('evidencia favorable anterior provisional')
    if weak and not x['major_injury'] and 19<=age<=30:
        pa=-2 if r<=-.40 and prev<=-.30 else -1
        reasons.append('rendimiento bajo repetido; historial anterior provisional')
    if r>=.25 and part>=.75 and x['ca']-x['start_ca']<3:
        ca=2 if r>=.45 else 1
        reasons.append('rendimiento alto; desarrollo natural limitado')
    if r<=-.25 and part>=.75 and not x['major_injury'] and x['ca']>=x['start_ca'] and age>=19:
        ca=-1;reasons.append('rendimiento bajo sin descenso natural observado')
    if x['major_injury'] and r<0:reasons.append('proteccion por lesion mayor registrada')
    newpa=max(x['ca'],min(200,x['pa']+max(-5,min(8,pa))))
    newca=max(1,min(newpa,x['ca']+max(-3,min(3,ca))))
    return dict(expected=expected,residual=r,strength_proxy=strength,delta_pa=newpa-x['pa'],delta_ca=newca-x['ca'],new_pa=newpa,new_ca=newca,reasons=reasons)
def run(rows):
    if len({x['uid'] for x in rows})!=len(rows):raise ValueError('duplicate uid')
    cohorts=collections.defaultdict(list); comps=collections.defaultdict(list)
    for x in rows:
        if valid(x):
            cohorts[x['competition'],role(x['position'])].append(x)
            comps[x['competition']].append(x)
    out=[]
    for x in rows:
        y=dict(x,status='held_insufficient_comparison',write_authorized=False,season_closed=False)
        if valid(x) and len(comps[x['competition']])>=40:
            ex=benchmark(x,cohorts[x['competition'],role(x['position'])])
            if ex is not None:
                strength=statistics.median(p['start_ca'] for p in comps[x['competition']] if p['uid']!=x['uid'])
                y.update(decide(x,ex,strength),status='preview_only')
        out.append(y)
    return out
def report(rows):
    a=[x for x in rows if x['status']=='preview_only']
    def dist(k):return dict(collections.Counter('up' if x[k]>0 else 'down' if x[k]<0 else 'same' for x in a))
    return dict(total=len(rows),evaluated=len(a),held=len(rows)-len(a),competitions=len({x['competition'] for x in a}),
       pa=dist('delta_pa'),ca=dist('delta_ca'),old_pa_same_subset=dist('old_pa'),old_ca_same_subset=dist('old_ca'),
       net_pa=sum(x['delta_pa'] for x in a),net_ca=sum(x['delta_ca'] for x in a),
       old_net_pa_same_subset=sum(x['old_pa'] for x in a),old_net_ca_same_subset=sum(x['old_ca'] for x in a),
       write_authorized=False,season_closure_verified=False,competition_identity_inferred=True,
       examples=[x for x in rows if x['uid'] in (2000320997,16254093,2000447536,2000490976)])
if __name__=='__main__':
    rows=run(json.loads((ROOT/'entrada_2028.json').read_text(encoding='utf-8')))
    (ROOT/'resultados_2028.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
    r=report(rows)
    (ROOT/'informe_2028.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(r,ensure_ascii=False,indent=2))
