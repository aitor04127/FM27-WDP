"""WDP 0.9.52 experimental offline proposals. Never connects to FM or authorizes writes."""
import collections, math, statistics, json, argparse
from pathlib import Path
from motor_comparativo import role, valid
from motor_inteligencia import benchmark, percentile
from motor_equilibrio import decide as baseline, stats, history

# Weights are provisional design parameters, not calibrated FM facts.
METRICS={
 'GK':{'save_percent':.30},
 'DC':{'tackles_completed_per_90':.09,'interceptions_per_90':.12,'headers_won_percent':.11,'pass_completion_percent':.06},
 'FB':{'tackles_completed_per_90':.08,'interceptions_per_90':.08,'key_passes_per_90':.10,'expected_assists_per_90':.10},
 'DM':{'tackles_completed_per_90':.10,'interceptions_per_90':.12,'pass_completion_percent':.12},
 'MC':{'key_passes_per_90':.10,'pass_completion_percent':.10,'interceptions_per_90':.08,'expected_assists_per_90':.08},
 'AMC':{'key_passes_per_90':.12,'expected_assists_per_90':.12,'expected_goals_per_90':.08},
 'WIDE':{'dribbles_per_90':.10,'expected_assists_per_90':.10,'expected_goals_per_90':.10,'key_passes_per_90':.06},
 'ST':{'expected_goals_per_90':.22,'expected_assists_per_90':.08},
 'STC':{'expected_goals_per_90':.22,'expected_assists_per_90':.08},
}
def number(v,lo,hi):return type(v) in (float,int) and math.isfinite(v) and lo<=v<=hi

def metric(row,key):
    if row.get('advanced_verified') is not True:return None
    a=row.get('advanced')
    if not isinstance(a,dict):return None
    v=a.get(key)
    return v if number(v,0,100 if key.endswith('percent') else 30) else None

def enhanced(x,group,b):
    out=dict(b); additions={}; composite=b['performance_percentile']; used=0
    peers=[y for y in group if y['uid']!=x['uid'] and abs(y['age_start']-x['age_start'])<=b['age_range'] and abs(y['start_ca']-x['start_ca'])<=b['ca_range']]
    for key,weight in METRICS.get(role(x['position']),{}).items():
        value=metric(x,key); pairs=[(metric(y,key),math.exp(-abs(y['age_start']-x['age_start'])/3-abs(y['start_ca']-x['start_ca'])/18)) for y in peers]
        pairs=[(v,w) for v,w in pairs if v is not None]
        if value is None or len(pairs)<12 or len(pairs)<.65*len(peers):continue
        vs,ws=zip(*pairs); effective=sum(ws)**2/sum(w*w for w in ws)
        if effective<10:continue
        p=percentile(value,vs,ws);additions[key]=round(p,3);used+=weight
        out.setdefault('_metric_adjust',0);out['_metric_adjust']+=weight*(p-composite)
    out['performance_percentile']=max(0,min(100,composite+out.pop('_metric_adjust',0)))
    out['advanced_percentiles']=additions;out['advanced_weight']=round(used,3)
    # Expectations based on *starting* PA gap, not PA after the season.
    start=x.get('start_pa'); ex=None; count=0
    if x.get('baseline_pa_verified') is True and number(start,x['start_ca'],200):
        gap=start-x['start_ca']; p=[y for y in peers if y.get('baseline_pa_verified') is True and number(y.get('start_pa'),y['start_ca'],200) and abs((y['start_pa']-y['start_ca'])-gap)<=15]
        if len(p)>=12:
            ws=[math.exp(-abs(y['age_start']-x['age_start'])/3-abs(y['start_ca']-x['start_ca'])/18-abs((y['start_pa']-y['start_ca'])-gap)/12) for y in p]
            if sum(ws)**2/sum(w*w for w in ws)>=10:
                ex=sum(y['league_rating']*w for y,w in zip(p,ws))/sum(ws);count=len(p)
    out['potential_expected_rating']=ex;out['potential_peer_count']=count
    out['potential_residual']=None if ex is None else x['league_rating']-ex
    return out

def medical(x):
    """Independent, dated-season medical evidence. Unknown is never healthy or injured by inference."""
    m=x.get('medical')
    held={'status':'medical_unverified','loss':0,'reasons':[]}
    if not isinstance(m,dict) or m.get('verified') is not True or m.get('coverage_complete') is not True or m.get('season')!=x.get('season'):return held
    fields={'days_out':(0,366),'major_episodes':(0,30),'prior_major_seasons':(0,3),'post_minutes':(0,10000),'post_residual':(-9,9),'pre_residual':(-9,9)}
    if any(not number(m.get(k),*bounds) for k,bounds in fields.items()):return held
    if any(type(m[k]) is not int for k in ('days_out','major_episodes','prior_major_seasons','post_minutes')):return held
    days=m['days_out']; recurring=m['major_episodes']>=2 or m['prior_major_seasons']>=2
    natural=x['ca']-x['start_ca']; deterioration=m['pre_residual']-m['post_residual']
    if days<90 or m['major_episodes']==0:return {'status':'medical_no_long_injury','loss':0,'reasons':[]}
    if m['post_minutes']<900:return {'status':'medical_wait_recovery','loss':0,'reasons':['recuperacion sin muestra suficiente; no se presume perdida permanente']}
    if deterioration<.25 or m['post_residual']>-.18:return {'status':'medical_recovered','loss':0,'reasons':['sin deterioro deportivo persistente tras recuperacion']}
    # Require actual post-return deterioration plus exposure; never penalize injury duration alone.
    loss=2 if days>=180 else 1
    if recurring:loss+=2
    if days>=270 and x['age_start']<=23:loss+=1
    if deterioration>=.55 and natural<=-3:loss+=1
    loss=min(6,loss)
    # Existing PA reduction in FM during season offsets our proposed reduction when known.
    if x.get('baseline_pa_verified') is True and number(x.get('start_pa'),1,200):loss=max(0,loss-max(0,x['start_pa']-x['pa']))
    return {'status':'medical_persistent_decline','loss':loss,'reasons':['lesion prolongada con deterioro observado tras regreso']+(['reincidencia documentada'] if recurring else [])}

def evaluate(x,b,strength):
    # The conservative old engine is unchanged; new evidence only refines its proposal.
    med=medical(x); old=baseline(x,b,strength); pa=old['delta_pa'];ca=old['delta_ca']; reasons=list(old['reasons'])
    if med['status'] in ('medical_persistent_decline','medical_wait_recovery','medical_recovered') or x['major_injury']:
        # Distinguish sporting failure from injury-related decline; do not stack the two losses.
        pa=max(0,pa);ca=max(0,ca)
        if med['loss']:
            pa=-med['loss'];ca=0
            reasons=[r for r in reasons if 'proteccion' not in r and 'sin penalizacion' not in r and 'deficiente' not in r and 'inferior' not in r]
        reasons+=med['reasons']
    else:
        residual=b.get('potential_residual'); part=min(1,x['league_matches']/30,x['league_minutes']/2400)
        if residual is not None and part>=.75 and b['effective_peers']>=10:
            if residual<=-.30 and b['rating_percentile']<=20 and b['performance_percentile']<=20 and b['residual']<=-.18:
                pa=min(pa,-2);reasons.append('rendimiento inferior tambien a expectativas de potencial inicial')
            elif residual>=.30 and b['rating_percentile']>=80 and b['performance_percentile']>=80 and b['residual']>=.18 and pa>0 and any(o['percentile']>=90 and o['residual']>=.25 and o['minutes']>=1800 for o in history(x)[:1]):
                pa=min(8,pa+1) if pa<=8 else pa;reasons.append('supera expectativas iniciales con historial comparable')
        if pa<0 and x.get('baseline_pa_verified') is True and number(x.get('start_pa'),1,200):
            offset=max(0,x['start_pa']-x['pa']);pa=min(0,pa+offset)
            if offset:reasons.append('descuento de reduccion PA ya aplicada por FM')
    if pa>0:
        cap=1 if x['pa']>=190 else 3 if x['pa']>=180 else 20
        pa=min(pa,cap)
    newpa=max(x['ca'],min(200,x['pa']+max(-6,min(20,pa))))
    newca=max(1,min(newpa,x['ca']+max(-3,min(3,ca))))
    return dict(new_pa=newpa,new_ca=newca,delta_pa=newpa-x['pa'],delta_ca=newca-x['ca'],reasons=reasons,medical_status=med['status'],medical_loss_target=med['loss'],write_authorized=False)

def run(data):
    rows=data['rows'];ids=[x['uid'] for x in rows]
    if len(set(ids))!=len(ids):raise ValueError('UID duplicado')
    groups=collections.defaultdict(list); comps=collections.defaultdict(list)
    def eligible(x):return valid(x) and number(x.get('age_start'),14,65)
    for x in rows:
        if eligible(x):groups[x['competition'],role(x['position'])].append(x);comps[x['competition']].append(x)
    out=[]
    for x in rows:
        y=dict(x,status='held_insufficient_comparison',write_authorized=False)
        if eligible(x) and len(comps[x['competition']])>=40:
            group=groups[x['competition'],role(x['position'])];b=benchmark(x,group)
            if b:
                b=enhanced(x,group,b);strength=statistics.median(p['start_ca'] for p in comps[x['competition']] if p['uid']!=x['uid'])
                y.update(b,**evaluate(x,b,strength),status='preview_only',strength_proxy=strength)
        out.append(y)
    # Inactivity remains in legacy motor, separate from medical absence.
    from motor_inteligencia import inactivity
    inactive=[x|inactivity(x) for x in data.get('inactivity_candidates',[])]
    if len({x['uid'] for x in out+inactive})!=len(out)+len(inactive):raise ValueError('UID duplicado entre poblaciones')
    return dict(rows=out,inactivity=inactive,write_authorized=False,season_closure_verified=False,native_save_identity_verified=False)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('input',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
    r=run(json.loads(a.input.read_text(encoding='utf-8')))
    with a.output.open('x',encoding='utf-8') as f:json.dump(r,f,ensure_ascii=False,allow_nan=False,indent=2)
    print(json.dumps(stats([x for x in r['rows'] if x['status']=='preview_only']),ensure_ascii=False))
if __name__=='__main__':main()
