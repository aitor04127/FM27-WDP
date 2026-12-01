"""WDP 0.9.63: medical evidence audit and medical scenario lab. No game writes."""
import argparse, collections, datetime as dt, json
from pathlib import Path
from comparar import SAVES
from extraer_temporada import read_save, unique, sha, verify_motor, prepare, date, age
from contrastar_historial import reader_index, archive_read
from ligas_jugables import catalog, read_catalog_metadata
from evaluar_jugables import scope_members, preview_rows
from auditar_avanzado import enrich
from recuperar_jugables import recovered, decisions
from inteligencia_historica import past_pool, observations
from motor_avanzado import evaluate, number
from motor_equilibrio import stats


def injury_index(state):
    """Dates of occurrence and estimated return never joined. Reader IDs are save-local."""
    lookup=reader_index(unique(state['players'])); result=collections.defaultdict(lambda:dict(history=collections.defaultdict(set),typed=set(),uncertain=False)); counts=collections.Counter()
    for r in state['injuries']:
        u=lookup.get(r.get('reader'))
        if u is None:counts['unmatched']+=1;continue
        x=result[u];kind=r.get('kind'); counts[str(kind)]+=1
        try: d=date(r['date'])
        except (ValueError,TypeError,KeyError):
            x['uncertain']=True;counts['missing_date']+=1;continue
        if kind=='TYPED':
            x['typed'].add((d,r.get('type_id')));continue
        if kind!='HISTORY' or d>date(state['game_date']):
            x['uncertain']=True;counts['unexpected_history']+=1;continue
        sev=r.get('severity')
        if sev not in ('SLIGHT','MINOR','MODERATE','MAJOR'):
            x['uncertain']=True;counts['unknown_severity']+=1
        x['history'][d].add(sev)
    return result,dict(counts)


def major_dates(entry,lo,hi):
    return sorted(d for d,s in entry.get('history',{}).items() if lo<d<=hi and s=={'MAJOR'})


def medical_audit(old,cur,members,rows,obs):
    a,b=unique(old['players']),unique(cur['players']); ix,ic=injury_index(old); iy,jc=injury_index(cur)
    start,end=map(date,(old['game_date'],cur['game_date'])); previous=start.replace(year=start.year-1)
    trial=[dict(x,prior_comparable=[dict(obs[x['uid']],verified=True)] if x['uid'] in obs else []) for x in rows]
    result,_=decisions(trial,True); ev={x['uid']:x for x in result}; by={x['uid']:x for x in rows}
    counters=collections.Counter(); by_comp=collections.defaultdict(collections.Counter); examples=[]; risk=[]
    for u,p in b.items():
        cs=members.get(p['team'],set())
        if len(cs)!=1:continue
        c=next(iter(cs)); count=by_comp[str(c)];count['roster']+=1;counters['roster']+=1
        if u not in a or a[u]['birth']!=p['birth']:
            counters['missing_baseline_identity']+=1;continue
        x=iy.get(u,{}); y=ix.get(u,{})
        now=major_dates(x,start,end); old_major=major_dates(y,previous,start); corroborated=sorted(set(old_major)&set(major_dates(x,previous,start)))
        ambiguous=x.get('uncertain',False) or any(len(v)>1 for d,v in x.get('history',{}).items() if start<d<=end)
        z=ev.get(u);r=by.get(u);h=obs.get(u); delta=p['ca']-a[u]['ca']
        flags=[]
        if z:flags.append('evaluated')
        if r and r['major_injury']:flags.append('legacy_protection_flag')
        if x.get('typed'):flags.append('typed_return_present')
        if ambiguous:flags.append('uncertain_history')
        if now:flags.append('major_date_observed')
        if len(now)>=2:flags.append('multiple_major_dates')
        if now and corroborated:flags.append('major_dates_in_consecutive_intervals')
        if now and delta<0:flags.append('annual_ca_decline')
        if now and h and z and h['residual']-z['residual']>=.25 and z['residual']<=-.18:flags.append('annual_relative_performance_decline')
        if r and r['major_injury'] and not now:flags.append('legacy_protection_without_unambiguous_major_date')
        if now and not z:flags.append('major_history_without_evaluation')
        for f in flags:count[f]+=1;counters[f]+=1
        if not now:continue
        record=dict(uid=u,name=p['name'],competition=c,age_start=age(date(p['birth']),start),major_dates=[d.isoformat() for d in now],prior_corroborated_major_dates=[d.isoformat() for d in corroborated],typed_expected_dates=[dict(date=d.isoformat(),type_id=t) for d,t in sorted(x.get('typed',set()),key=lambda k:(k[0],str(k[1])))],start_ca=a[u]['ca'],end_ca=p['ca'],start_pa=a[u]['pa'],end_pa=p['pa'],annual_ca_delta=delta,annual_prior_rating=h['rating'] if h else None,annual_current_rating=z['rating'] if z else None,annual_prior_residual=h['residual'] if h else None,annual_current_residual=z['residual'] if z else None,control_delta_pa=z['delta_pa'] if z else None,flags=flags,actual_duration_verified=False,post_return_performance_verified=False,medical_penalty_authorized=False,write_authorized=False)
        examples.append(record)
        if delta<0 and (len(now)>=2 or corroborated):risk.append(record)
    # Ranking is for inspection only; annual decline is NOT proof of injury sequelae.
    risk.sort(key=lambda r:(-int('annual_relative_performance_decline' in r['flags']),-len(r['major_dates']),r['annual_ca_delta'],r['uid']))
    recovered_examples=sorted((r for r in examples if len(r['major_dates'])>=2 and r['annual_ca_delta']>=0),key=lambda r:(-r['annual_ca_delta'],r['uid']))
    return dict(counts=dict(counters),by_competition={k:dict(v) for k,v in by_comp.items()},records_old=ic,records_current=jc,control=stats(result),priority_review=risk[:20],positive_ca_examples=recovered_examples[:10],actual_medical_penalties=0,actual_duration_verified=False,post_return_performance_verified=False,write_authorized=False)


def union_days(intervals,start,end):
    """Count actual lost calendar days once, in [start,end); return date excluded."""
    if end<=start:raise ValueError('invalid season interval')
    spans=[]
    for a,b in intervals:
        if a>=b:raise ValueError('invalid injury interval')
        a,b=max(a,start),min(b,end)
        if a<b:spans.append((a,b))
    merged=[]
    for a,b in sorted(spans):
        if merged and a<=merged[-1][1]:merged[-1]=(merged[-1][0],max(b,merged[-1][1]))
        else:merged.append((a,b))
    return sum((b-a).days for a,b in merged)


def evidence_from_confirmed(x,start,end,episodes,pre,post,prior_major_seasons=0,*,coverage_complete=False):
    """Adapter for FUTURE independently confirmed actual injury and performance evidence.
    Not called with raw saves. A projected return is never an actual return.
    Returns None if full evidence is not available. All inputs must be explicitly confirmed.
    """
    if coverage_complete is not True or not episodes or not isinstance(pre,dict) or not isinstance(post,dict):return None
    if pre.get('verified') is not True or post.get('verified') is not True:return None
    if not number(pre.get('residual'),-9,9) or not number(post.get('residual'),-9,9):return None
    if type(pre.get('minutes')) is not int or pre['minutes']<900 or type(post.get('minutes')) is not int or post['minutes']<0:return None
    if type(prior_major_seasons) is not int or not 0<=prior_major_seasons<=3:return None
    spans=[];major=set()
    try:
        for r in episodes:
            if r.get('verified') is not True or r.get('actual_return_verified') is not True:return None
            a,b=date(r['start']),date(r['actual_return'])
            if b>end or a>=b:return None
            if r.get('severity') not in ('SLIGHT','MINOR','MODERATE','MAJOR'):return None
            if b>start and a<end:
                spans.append((a,b))
                if r['severity']=='MAJOR':major.add(a)
        if not spans:return None
        if date(pre['end'])>min(a for a,b in spans) or date(post['start'])<max(b for a,b in spans) or date(post['start'])>date(post['end']) or date(post['end'])>end:return None
        days=union_days(spans,start,end)
    except (ValueError,TypeError,KeyError):return None
    return dict(verified=True,coverage_complete=True,season=x['season'],days_out=days,major_episodes=len(major),prior_major_seasons=prior_major_seasons,post_minutes=post['minutes'],post_residual=post['residual'],pre_residual=pre['residual'])


def scenario_lab():
    """Synthetic, deliberately not derived from real players or save rows."""
    x=dict(uid=1,competition=51,position='MC',age_start=21,age=22,ca=126,pa=160,start_ca=130,start_pa=160,baseline_pa_verified=True,season=2028,league_rating=6.4,league_matches=30,league_minutes=2400,fixture_count=38,goals90=.1,assists90=.1,major_injury=True,prior_comparable=[])
    b=dict(residual=-.5,performance_percentile=1,rating_percentile=1,peer_count=25,effective_peers=20,age_range=2,ca_range=12,potential_residual=-.5)
    m=dict(verified=True,coverage_complete=True,season=2028,days_out=280,major_episodes=2,prior_major_seasons=2,post_minutes=1000,post_residual=-.5,pre_residual=.2)
    cases=[('unknown_duration',{},dict(verified=False)),('short_injury',{},dict(days_out=60,major_episodes=1,prior_major_seasons=0)),('full_recovery',{},dict(post_residual=.15)),('too_early_to_assess',{},dict(post_minutes=500)),('single_long_with_decline',{},dict(days_out=190,major_episodes=1,prior_major_seasons=0)),('recurrent_persistent_decline',{},{}),('fm_already_reduced_pa',dict(pa=157),{}),('ca_floor',dict(pa=126),{})]
    out=[]
    for name,p,o in cases:
        row=dict(x,**p,medical=dict(m,**o));r=evaluate(row,b,145);out.append(dict(case=name,**r))
    return out


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('folder',type=Path);args=parser.parse_args();verify_motor()
    refs=[SAVES[0],SAVES[2]];paths=[args.folder/r[0] for r in refs]
    for path,ref in zip(paths,refs):
        if not path.is_file() or sha(path)!=ref[1]:raise ValueError('Referencia incorrecta: '+path.name)
    old=read_save(paths[0],True);cur=read_save(paths[1],True)
    for state,ref in zip((old,cur),refs):
        if (state['sha'],state['game_date'],len(state['players']))!=(ref[1],ref[2],ref[3]):raise ValueError('Estado incompatible')
    original,_,report=prepare(old,cur);tables,teams,comps,w=read_catalog_metadata(paths[1]);start,end=map(date,(old['game_date'],cur['game_date']))
    inventory=catalog(cur,tables,teams,comps,original,start,end);members,diagnostics=scope_members(cur,inventory,start,end)
    data,coverage=preview_rows(old,cur,members,diagnostics,original);archive,hw=archive_read(paths[1]);extra,counts=recovered(old,cur,archive,members,diagnostics,data['rows'])
    rows=enrich({'rows':data['rows']+extra},old,cur)['rows'];old_archive,ow=archive_read(paths[0]);past,pc=past_pool(old,cur,old_archive,archive);obs,oc=observations(past,rows,old,cur)
    print('Auditando lesiones, recurrencia y disponibilidad de evidencia real...',flush=True)
    result=dict(schema=1,tool='WDP 0.9.63 medical evidence audit',scope='male playable only, user declared, exact checkpoint',extraction=report,coverage=coverage,archive_candidates=counts,history_counts=oc,medical=medical_audit(old,cur,members,rows,obs),synthetic_scenarios=scenario_lab(),warnings=dict(metadata=w,archive=hw,old_archive=ow),historical_year_verified=False,automatic_playable_detection=False,season_closure_verified=False,native_save_identity_verified=False,write_authorized=False,limitations=['HISTORY occurrence dates and TYPED expected returns cannot be paired safely.','No actual injury duration or post-return match performance in this reader. Annual decline is not causation.','Prior history is rolling and date corroboration is not an independent check.','No new medical PA changes to real-player proposals. Scenario lab is synthetic.','No game or mod writes.'])
    for path,ref in zip(paths,refs):
        if sha(path)!=ref[1]:raise ValueError('Guardado modificado durante lectura')
    out=Path(__file__).resolve().parent/('inteligencia_medica_'+dt.datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json')
    with out.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)
    print('Informe creado:',out,flush=True)
if __name__=='__main__':main()
