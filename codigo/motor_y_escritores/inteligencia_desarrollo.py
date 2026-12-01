"""WDP 0.9.64: scoped development and inactivity evidence audit. No game writes."""
import argparse, collections, datetime as dt, json, statistics
from pathlib import Path
from comparar import SAVES
from extraer_temporada import read_save, unique, sha, verify_motor, prepare, date, age
from contrastar_historial import reader_index, archive_read
from ligas_jugables import catalog, read_catalog_metadata
from evaluar_jugables import scope_members, preview_rows
from inteligencia_medica import injury_index, major_dates
from motor_comparativo import role
from recuperar_jugables import TIER


def activity_status(values, archive_positive=False):
    # Active aggregate rows overlap. Never sum them or infer full coverage.
    if archive_positive or any(any(type(n) is int and n>0 for n in r) for r in values):
        return 'positive_activity_observed'
    if not values:return 'no_activity_rows'
    if all(len(r)==2 and all(type(n) is int and n==0 for n in r) for r in values):return 'explicit_zero_rows_unverified'
    return 'activity_unknown'


def growth_comparison(x, peers):
    # Match beginning CA, PA headroom, age and role within local league or equivalent Spanish tier.
    p=[y['growth'] for y in peers if y['uid']!=x['uid'] and abs(y['age']-x['age'])<=2 and abs(y['start_ca']-x['start_ca'])<=12 and abs(y['headroom']-x['headroom'])<=15]
    if len(p)<12:return None
    median=statistics.median(p)
    return dict(peer_count=len(p),median_growth=median,growth_shortfall=median-x['growth'])


def audit(old,cur,members,archive):
    start,end=map(date,(old['game_date'],cur['game_date'])); previous=unique(old['players']); now=unique(cur['players']); ix=reader_index(now)
    injuries,_=injury_index(cur); ah=set()
    for r in archive:
        u=ix.get(r.get('reader'))
        if u is not None and r.get('year')==2027 and (type(r.get('minutes')) is int and r['minutes']>0 or type(r.get('rated')) is int and r['rated']>0):ah.add(u)
    counts=collections.Counter(); by=collections.defaultdict(collections.Counter); groups=collections.defaultdict(list); rows=[]; activity_examples=[]
    for u,p in now.items():
        cs=members.get(p['team'],set())
        if len(cs)!=1:continue
        c=next(iter(cs)); count=by[str(c)]; count['roster']+=1; counts['roster']+=1
        values=cur['activity'].get(p['reader'],cur['activity'].get(str(p['reader']),[]))
        s=activity_status(values,u in ah); count[s]+=1; counts[s]+=1
        if u not in previous or p['birth']!=previous[u]['birth']:
            count['missing_baseline']+=1; counts['missing_baseline']+=1;continue
        q=previous[u]; a=age(date(p['birth']),start); med=injuries.get(u,{})
        major=bool(major_dates(med,start,end)); uncertain=med.get('uncertain',False) or bool(med.get('typed')) or any(len(v)>1 for d,v in med.get('history',{}).items() if start<d<=end)
        x=dict(uid=u,name=p['name'],competition=c,age=a,start_ca=q['ca'],end_ca=p['ca'],start_pa=q['pa'],end_pa=p['pa'],headroom=q['pa']-q['ca'],growth=p['ca']-q['ca'],role=role(p['position']),activity_status=s,major_date_observed=major,medical_uncertain=uncertain,availability_verified=False,write_authorized=False)
        if s!='positive_activity_observed':activity_examples.append(x)
        if not 16<=a<=25 or x['headroom']<10:continue
        count['young_with_headroom']+=1;counts['young_with_headroom']+=1
        if p['team']!=q['team'] or not p['position'] or role(q['position'])!=x['role']:
            count['changed_context']+=1;counts['changed_context']+=1;continue
        rows.append(x);groups[c,x['role']].append(x)
    reviews=[]
    for x in rows:
        c=x['competition']; count=by[str(c)];g=groups[c,x['role']];b=growth_comparison(x,g);mode='local'
        if b is None and c in TIER:
            g=[y for k,v in groups.items() if k[1]==x['role'] and TIER.get(k[0])==TIER[c] for y in v];b=growth_comparison(x,g);mode='same_tier'
        if b is None:count['insufficient_growth_peers']+=1;counts['insufficient_growth_peers']+=1;continue
        count['growth_comparison_available']+=1;counts['growth_comparison_available']+=1
        # This is a review flag, not proof of stagnation, availability or injury causation.
        if b['median_growth']>=3 and b['growth_shortfall']>=4 and x['growth']<=1:
            count['one_year_growth_shortfall']+=1;counts['one_year_growth_shortfall']+=1
            if x['major_date_observed'] or x['medical_uncertain']:count['shortfall_medical_flag']+=1;counts['shortfall_medical_flag']+=1
            reviews.append(dict(x,**b,peer_mode=mode,history_verified=False))
    return dict(counts=dict(counts),by_competition={k:dict(v) for k,v in by.items()},growth_review=sorted(reviews,key=lambda r:(-r['growth_shortfall'],r['uid']))[:30],activity_review=sorted(activity_examples,key=lambda r:(-r['headroom'],r['uid']))[:30],actual_new_penalties=0,write_authorized=False)


def experimental_loss(x, years, base_delta=0):
    """Synthetic/future adapter. Requires independent evidence for each consecutive closed season.
    Never called with raw saves. Does not stack losses or change CA.
    """
    def held(reason):return dict(status=reason,delta_pa=base_delta,write_authorized=False)
    if not (type(x.get('ca')) is int and type(x.get('pa')) is int and type(x.get('start_pa')) is int and 1<=x['ca']<=x['pa']<=200 and 1<=x['start_pa']<=200 and type(base_delta) is int and x['ca']<=x['pa']+base_delta<=200):raise ValueError('invalid PA inputs')
    if len(years)<2 or x.get('identity_verified') is not True:return held('insufficient_verified_history')
    for i,y in enumerate(years[:2]):
        if y.get('season')!=x.get('season',2028)-i or any(y.get(k) is not True for k in ('closed','coverage_verified','availability_verified','context_verified')) or y.get('major_injury') is not False:return held('insufficient_verified_history')
        if type(y.get('minutes')) is not int or y['minutes']<0 or type(y.get('matches')) is not int or y['matches']<0 or (y['minutes']>0)!=(y['matches']>0):return held('invalid_activity')
    if base_delta>0:return held('positive_sporting_evidence')
    a,b=years[:2]; loss=0;reason='no_persistent_shortfall'
    if all(y['minutes']==0 and y['matches']==0 for y in (a,b)):
        loss=1 if x['age']<21 or x.get('role')=='GK' else 2;reason='verified_two_seasons_inactive'
    elif 18<=x['age']<=25 and all(type(y.get('growth')) is int and type(y.get('expected_growth')) in (int,float) and 3<=y['expected_growth']<=30 and y['expected_growth']-y['growth']>=4 and y['growth']<=1 and y['minutes']>=900 for y in (a,b)) and x['pa']-x['ca']>=10:
        loss=3;reason='verified_persistent_growth_shortfall'
    if loss:loss=max(0,loss-max(0,x['start_pa']-x['pa']))
    delta=max(x['ca']-x['pa'],min(base_delta,-loss))
    return dict(status=reason,delta_pa=delta,new_pa=x['pa']+delta,write_authorized=False)


def scenario_lab():
    x=dict(ca=110,pa=160,start_pa=160,age=22,role='MC',season=2028,identity_verified=True)
    y=dict(season=2028,closed=True,coverage_verified=True,availability_verified=True,context_verified=True,major_injury=False,minutes=1800,matches=25,growth=0,expected_growth=6)
    pairs=lambda a,b:[dict(y,**a),dict(y,**dict({'season':2027},**b))]
    cases=[('persistent_stagnation',{},pairs({},{}),0),('normal_development',{},pairs({'growth':6},{}),0),('one_season_only',{},[y],0),('two_inactive_seasons',{},pairs({'minutes':0,'matches':0},{'minutes':0,'matches':0}),0),('unknown_availability',{},pairs({'availability_verified':False},{}),0),('major_injury',{},pairs({'major_injury':True},{}),0),('fm_already_reduced_pa',{'pa':158},pairs({},{}),0),('existing_sporting_penalty',{},pairs({},{}),-2),('existing_positive_evidence',{},pairs({},{}),2)]
    return [dict(case=n,**experimental_loss(dict(x,**p),ys,d)) for n,p,ys,d in cases]


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('folder',type=Path);args=parser.parse_args();verify_motor()
    refs=[SAVES[0],SAVES[2]];paths=[args.folder/r[0] for r in refs]
    for path,ref in zip(paths,refs):
        if not path.is_file() or sha(path)!=ref[1]:raise ValueError('Referencia incorrecta: '+path.name)
    old=read_save(paths[0],False);cur=read_save(paths[1],True)
    for state,ref in zip((old,cur),refs):
        if (state['sha'],state['game_date'],len(state['players']))!=(ref[1],ref[2],ref[3]):raise ValueError('Estado incompatible')
    original,_,report=prepare(old,cur);tables,teams,comps,w=read_catalog_metadata(paths[1]);start,end=map(date,(old['game_date'],cur['game_date']))
    inventory=catalog(cur,tables,teams,comps,original,start,end);members,diagnostics=scope_members(cur,inventory,start,end)
    _,coverage=preview_rows(old,cur,members,diagnostics,original);archive,hw=archive_read(paths[1])
    print('Auditando actividad y desarrollo de CA en ligas jugables...',flush=True)
    result=dict(schema=1,tool='WDP 0.9.64 development evidence audit',scope='male playable only, user declared, exact checkpoint',extraction=report,coverage=coverage,development=audit(old,cur,members,archive),synthetic_scenarios=scenario_lab(),warnings=dict(metadata=w,archive=hw),automatic_playable_detection=False,season_closure_verified=False,native_save_identity_verified=False,write_authorized=False,limitations=['Zero rows do not prove inactivity; no full youth/reserve/official coverage or medical availability verification.','Archived positive activity is a conservative signal only; year attribution still experimental.','One interval of growth; peers based on current competition and same club at endpoints, not verified historical membership. No real-player PA proposals changed.','No game or mod writes.'])
    for path,ref in zip(paths,refs):
        if sha(path)!=ref[1]:raise ValueError('Guardado modificado durante lectura')
    out=Path(__file__).resolve().parent/('inteligencia_desarrollo_'+dt.datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json')
    with out.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)
    print('Informe creado:',out,flush=True)
if __name__=='__main__':main()
