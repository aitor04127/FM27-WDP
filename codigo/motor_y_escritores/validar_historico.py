"""WDP 0.9.54: archive discovery and counterfactual metric sensitivity, offline only."""
import argparse, collections, datetime as dt, json, math
from pathlib import Path
from comparar import SAVES
from extraer_temporada import read_save, unique, sha, verify_motor, prepare, METRICS
from auditar_avanzado import enrich
from motor_avanzado import run
from motor_comparativo import role
from motor_equilibrio import stats

def clean(v):
    return v if type(v) in (int,float) and math.isfinite(v) else None

def experiment(data):
    # This internal switch tests sensitivity assuming the input fields were correct.
    # It is NOT field validation; never persist the input switch or authorized proposals.
    control=run(data)
    hypothetical=run(dict(data,rows=[dict(x,advanced_verified=True) for x in data['rows']]))
    a={x['uid']:x for x in control['rows'] if x['status']=='preview_only'}
    b={x['uid']:x for x in hypothetical['rows'] if x['status']=='preview_only'}
    if a.keys()!=b.keys(): raise ValueError('Different evaluation population')
    ids=sorted(a); diff=[u for u in ids if any(a[u][k]!=b[u][k] for k in ('delta_ca','delta_pa'))]
    used=[u for u in ids if b[u].get('advanced_weight',0)>0]
    by_role={}
    for r in sorted({role(b[u]['position']) for u in ids}):
        members=[u for u in ids if role(b[u]['position'])==r]
        by_role[r]=dict(evaluated=len(members),with_advanced_weight=sum(b[u].get('advanced_weight',0)>0 for u in members),changed=sum(a[u]['delta_pa']!=b[u]['delta_pa'] or a[u]['delta_ca']!=b[u]['delta_ca'] for u in members))
    examples=[]
    for u in sorted(diff,key=lambda u:(-abs(b[u]['delta_pa']-a[u]['delta_pa']),u))[:30]:
        x,y=a[u],b[u]
        examples.append(dict(uid=u,name=y.get('name'),position=y['position'],competition=y['competition'],rating=y['league_rating'],control_pa=x['delta_pa'],hypothetical_pa=y['delta_pa'],control_ca=x['delta_ca'],hypothetical_ca=y['delta_ca'],advanced_weight=y.get('advanced_weight'),advanced_percentiles=y.get('advanced_percentiles'),advanced=y.get('advanced'),write_authorized=False))
    samples=[]
    for r in sorted({role(b[u]['position']) for u in used}):
        ids_r=[u for u in used if role(b[u]['position'])==r]
        u=max(ids_r,key=lambda u:(abs(b[u]['delta_pa']-a[u]['delta_pa']), b[u].get('advanced_weight',0),b[u]['league_minutes'],-u))
        x=b[u];samples.append(dict(uid=u,name=x.get('name'),position=x['position'],competition_candidate=x['competition'],rated_appearances=x['league_matches'],minutes=x['league_minutes'],rating=x['league_rating'],goals90=x['goals90'],assists90=x['assists90'],advanced=x.get('advanced'),verification='pending_in_game'))
    return dict(status='COUNTERFACTUAL_NOT_VERIFIED',evaluated=len(ids),with_advanced_weight=len(used),changed_proposals=len(diff),control=stats(list(a.values())),hypothetical=stats(list(b.values())),by_role=by_role,examples=examples,field_check_samples=samples,write_authorized=False,season_closure_verified=False,native_save_identity_verified=False)

def archive_summary(rows, cur, sample_ids=()):
    players=unique(cur['players']); readers=collections.defaultdict(list)
    for u,p in players.items():readers[p['reader']].append(u)
    lookup={r:us[0] for r,us in readers.items() if len(us)==1}
    counts=collections.Counter(); years=collections.Counter(); kinds=collections.Counter(); covered=set(); league_covered=set(); samples=collections.defaultdict(list); sample_ids=set(sample_ids)
    for row in rows:
        counts['rows']+=1; u=lookup.get(row.player_uid); k=row.kind.name; year=row.season_year
        years[str(year)]+=1;kinds[k]+=1
        if u is None:counts['unmatched_rows']+=1;continue
        covered.add(u)
        if k=='LEAGUE':
            counts['league_rows']+=1;league_covered.add(u)
            if row.minutes>=900 and row.rated_appearances>=15 and clean(row.average_rating) is not None:counts['league_rows_with_minimum_sample']+=1
        if u in sample_ids and k in ('LEAGUE','OVERALL') and len(samples[u])<20:
            samples[u].append(dict(candidate_year=year,candidate_competition=row.competition_reference,kind=k,team_id=row.team_id,club_name=row.club_name,minutes=row.minutes,rated_appearances=row.rated_appearances,rating=clean(row.average_rating),goals=row.goals,assists=row.assists))
    return dict(status='ARCHIVE_CANDIDATES_ONLY',counts=dict(counts),unique_players=len(covered),unique_league_players=len(league_covered),candidate_year_counts=dict(years),kind_counts=dict(kinds),samples=[dict(uid=u,name=players[u]['name'],rows=rs) for u,rs in sorted(samples.items())],year_semantics_verified=False,competition_mapping_verified=False,prior_history_enabled=False)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder',type=Path);args=p.parse_args();verify_motor()
    paths=[args.folder/n for n,_,_,_ in SAVES]
    for path,(_,h,_,_) in zip(paths,SAVES):
        if not path.is_file() or sha(path)!=h:raise ValueError('Referencia incorrecta: '+path.name)
    old=read_save(paths[0],False);cur=read_save(paths[2],True)
    for state,ref in [(old,SAVES[0]),(cur,SAVES[2])]:
        if (state['sha'],state['game_date'],len(state['players']))!=(ref[1],ref[2],ref[3]):raise ValueError('Estado incompatible')
    data,_,report=prepare(old,cur);data=enrich(data,old,cur)
    print('Comparacion experimental de metricas (no verificadas)...',flush=True)
    trial=experiment(data)
    print('Buscando historial archivado...',flush=True)
    import fmsave, warnings
    try:
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter('always')
            with fmsave.open(paths[2],strict=True) as s:
                archive=archive_summary(s.player_season_history(),cur,[x['uid'] for x in trial['field_check_samples']])
            archive['warnings']=dict(collections.Counter(x.category.__name__ for x in w))
    except Exception as e:
        archive=dict(status='ARCHIVE_UNAVAILABLE',error_type=type(e).__name__,error=str(e),prior_history_enabled=False)
    for path,(_,h,_,_) in zip(paths,SAVES):
        if sha(path)!=h:raise ValueError('Guardado modificado durante lectura')
    out=Path(__file__).resolve().parent/('validacion_historica_'+dt.datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json')
    result=dict(schema=1,tool='WDP 0.9.54 archive and sensitivity',extraction=report,experiment=trial,archive=archive,write_authorized=False,native_save_identity_verified=False,season_closure_verified=False,medical_penalties_authorized=False,limitations=['Counterfactual only; metric attribution and build warning unresolved.','Archived year and competition reference not verified; no history fed into motor.','No expansion of original extraction gates.','No medical duration or recovery evidence.'])
    with out.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)
    print('Informe creado:',out,flush=True)
if __name__=='__main__':main()
