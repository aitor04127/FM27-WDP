"""WDP 0.9.26 offline preview. No game access, history writes or authorization."""
import collections,math,statistics,json
from pathlib import Path
from motor_comparativo import role,valid
ROOT=Path(__file__).parent

def percentile(value, peers, weights):
 return max(0,min(100,100*sum(w*(1 if v<value else .5 if v==value else 0) for v,w in zip(peers,weights))/sum(weights)))

def benchmark(x,group):
 for da,dc in [(2,12),(4,20),(6,30)]:
  p=[y for y in group if y['uid']!=x['uid'] and abs(y['age_start']-x['age_start'])<=da and abs(y['start_ca']-x['start_ca'])<=dc]
  w=[math.exp(-abs(y['age_start']-x['age_start'])/3-abs(y['start_ca']-x['start_ca'])/18) for y in p]
  eff=sum(w)**2/sum(v*v for v in w) if w else 0
  if len(p)<12 or eff<10:continue
  ex=sum(y['league_rating']*v for y,v in zip(p,w))/sum(w)
  rp=percentile(x['league_rating'],[y['league_rating'] for y in p],w)
  pos=role(x['position']); weights={'STC':(.20,.05),'ST':(.20,.05),'WIDE':(.12,.13),'AMC':(.10,.15),'MC':(.04,.08),'FB':(0,.08)}.get(pos,(0,0))
  metrics={}; composite=rp
  for k,mw in zip(('goals90','assists90'),weights):
   if mw and x.get(k) is not None and all(y.get(k) is not None for y in p):
    z=percentile(x[k],[y[k] for y in p],w);metrics[k]=z;composite+=mw*(z-rp)
  return dict(expected=ex,residual=x['league_rating']-ex,rating_percentile=rp,performance_percentile=composite,metric_percentiles=metrics,peer_count=len(p),effective_peers=eff,age_range=da,ca_range=dc,peer_age_mean=sum(y['age_start']*v for y,v in zip(p,w))/sum(w))
 return None

def finish(x,ca,pa,reason,limit=8):
 np=max(x['ca'],min(200,x['pa']+max(-5,min(limit,pa))))
 nc=max(1,min(np,x['ca']+max(-3,min(3,ca))))
 return dict(delta_ca=nc-x['ca'],delta_pa=np-x['pa'],new_ca=nc,new_pa=np,reasons=reason,write_authorized=False)

def decide(x,b,strength):
 r=b['residual']; pc=b['performance_percentile']; rp=b['rating_percentile']; age=x['age_start']; part=min(1,x['league_minutes']/2400,x['league_matches']/30); natural=x['ca']-x['start_ca']; reason=[];pa=ca=0;limit=8
 # Only consecutive, fully verified comparable observations can confirm extraordinary development or persistent underperformance.
 prior=[]
 for i,o in enumerate(x.get('prior_comparable',[])[:2]):
  if o.get('season')!=x.get('season',2028)-i-1 or not o.get('verified'):break
  prior.append(o)
 # Third season (second archived observation) tempers isolated reversals.
 strong=bool(prior and prior[0].get('verified') and prior[0]['percentile']>=90 and prior[0]['residual']>=.25 and prior[0]['minutes']>=1800)
 weak=bool(prior and prior[0].get('verified') and prior[0]['percentile']<=20 and prior[0]['residual']<=-.20 and prior[0]['minutes']>=1800)
 if len(prior)==2 and prior[1]['residual']<-.20:strong=False
 if len(prior)==2 and prior[1]['residual']>.25:weak=False
 # Older players can still emerge: stronger evidence, not a categorical age exclusion.
 factor=1 if age<=24 else .85 if age<=28 else .65 if age<=32 else .4
 if rp>=70 and pc>=75 and r>=.12 and part>=.65:
  raw=1 if pc<85 else 2 if pc<92 else 4 if pc<97 else 6
  if strong:raw+=2
  scale=1 if strength>=125 else .85 if strength>=90 else .65
  pa=math.floor(raw*factor*scale*part+.5)
  if pa:reason.append('rendimiento superior a pares de edad, posicion y CA')
 if weak and pc<=15 and rp<=20 and r<=-.22 and part>=.75 and not x['major_injury']:
  pa=-2 if r<=-.40 else -1;reason.append('bajo rendimiento comparable reiterado')
 # Exceptional exception: verified higher competitive level or repeated elite evidence, not transfer fee.
 # Only a strong previous comparable season and independently confirmed current competition/closure qualify.
 if (strong and x.get('competition_confirmed') and x.get('season_closed') and x.get('identity_verified')
     and not x['major_injury'] and b['peer_count']>=20 and b['age_range']<=4 and b['ca_range']<=20
     and pc>=97 and rp>=97 and r>=.50 and part>=.90 and strength>=125 and x['league_rating']>=7.4
     and (prior[0].get('strength',0)>=110)):
  raw=9+min(11,math.floor((r-.50)*20+max(0,natural-3)/2))
  pa=max(pa,math.floor(raw*(1 if age<=24 else .85 if age<=30 else .7)));limit=20
  reason.append('excepcion por irrupcion extraordinaria confirmada')
 if x['pa']>=190:pa=min(pa,1)
 elif x['pa']>=180:pa=min(pa,3)
 if r>=.25 and pc>=90 and part>=.75 and natural<3:ca=min(3,max(0,2+(r>=.45)-max(0,natural)))
 if r<=-.25 and pc<=20 and part>=.75 and natural>=0 and not x['major_injury']:ca=-1
 if x['major_injury'] and r<0:reason.append('proteccion por lesion mayor')
 return finish(x,ca,pa,reason,limit)

def inactivity(x):
 # years: latest first, one record per closed consecutive season, all official/reserve/youth coverage verified.
 # Absence of rows never counts as inactivity. Explicit evidence of availability and no major injury required.
 def held():return dict(status='held_inactivity_unverified',write_authorized=False)
 if not x.get('identity_verified') or not x.get('coverage_verified') or not x.get('injury_status_known') or not (1<=x['ca']<=x['pa']<=200):return held()
 ys=x.get('years',[]); streak=0
 if not ys or ys[0].get('season')!=x.get('season',2028):return held()
 for y in ys:
  if streak and y['season']!=ys[streak-1]['season']-1:break
  if not y.get('closed') or not y.get('coverage_verified') or not y.get('available') or y.get('major_injury') is not False or y.get('minutes')!=0 or y.get('matches')!=0:break
  streak+=1
 if not streak:return held()
 # Youth and backup goalkeepers retain PA longer. Natural CA decline offsets our correction.
 delay=(1 if x['age']<21 or role(x['position'])=='GK' else 0)
 desired=min(3,max(0,streak-delay)); natural_loss=max(0,x['start_ca']-x['ca']); ca=-max(0,desired-natural_loss)
 pa=-min(5,max(0,streak-1-delay))
 if x['age']>=32:pa=max(pa,-2)
 return dict(finish(x,ca,pa,[f'{streak} temporadas consecutivas sin competir con cobertura comprobada']),status='preview_inactivity',streak=streak)

def run(data):
 rows=data['rows']; assert len({x['uid'] for x in rows})==len(rows)
 groups=collections.defaultdict(list); comps=collections.defaultdict(list)
 for x in rows:
  if valid(x):groups[x['competition'],role(x['position'])].append(x);comps[x['competition']].append(x)
 out=[]
 for x in rows:
  y=dict(x,status='held_insufficient_comparison',write_authorized=False)
  if valid(x) and len(comps[x['competition']])>=40:
   b=benchmark(x,groups[x['competition'],role(x['position'])]);
   if b:
    strength=statistics.median(p['start_ca'] for p in comps[x['competition']] if p['uid']!=x['uid'])
    y.update(b,**decide(x,b,strength),status='preview_only',strength_proxy=strength)
  out.append(y)
 inactive=[dict(x,**{})|inactivity(x) for x in data['inactivity_candidates']]
 return dict(rows=out,inactivity=inactive)

def report(out,old):
 a=[x for x in out['rows'] if x['status']=='preview_only']; prev={x['uid']:x for x in old if x['status']=='preview_only'};both=[x for x in a if x['uid'] in prev]
 def summary(a):
  return {k:dict(distribution=dict(collections.Counter('up' if x[k]>0 else 'down' if x[k]<0 else 'same' for x in a)),net=sum(x[k] for x in a)) for k in ('delta_ca','delta_pa')}
 return dict(evaluated=len(a),held=len(out['rows'])-len(a),age_ranges=dict(collections.Counter(x['age_range'] for x in a)),comparison=summary(a),common_count=len(both),new_common=summary(both),old_common=summary([prev[x['uid']] for x in both]),inactivity_candidates=len(out['inactivity']),inactivity_evaluated=sum(x['status']=='preview_inactivity' for x in out['inactivity']),exceptional=sum('excepcion por irrupcion extraordinaria confirmada' in x['reasons'] for x in a),examples=[{k:x.get(k) for k in ('name','status','age_start','peer_count','age_range','ca_range','expected','league_rating','performance_percentile','goals90','assists90','delta_ca','delta_pa')} for x in out['rows'] if x['uid'] in (2000320997,16254093,2000447536,2000490976)],write_authorized=False,season_closure_verified=False)
if __name__=='__main__':
 data=json.loads((ROOT/'entrada_2028.json').read_text(encoding='utf-8'));old=json.loads((ROOT/'resultados_v0925.json').read_text(encoding='utf-8'));out=run(data);r=report(out,old)
 for name,value in [('resultados_2028.json',out),('informe_2028.json',r)]: (ROOT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps(r,ensure_ascii=False,indent=2))
