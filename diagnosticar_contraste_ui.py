"""Read-only UI/trace corroboration and calendar-year cumulative arithmetic.
Never treat a league category as an exact competition or authorize a writer.
"""
import argparse
from collections import Counter, defaultdict
from decimal import Decimal, ROUND_HALF_UP
import json, math, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'codigo/menu_0982'))
from eventos_guardado import FLAGS, latest_run, parse_operations, name_hash

COUNTERS=('starts','substitute_appearances','minutes','rated_appearances','goals','assists')
KEY=('player_uid','club_uid','team_id','team_slot','kind')

def rating_tenths(row):
    n=row['rated_appearances']; r=row['average_rating']
    if n==0:
        if r is not None: raise ValueError('Unexpected rating without appearances')
        return 0
    if type(r) not in (int,float) or not math.isfinite(r) or not 1<=r<=10: raise ValueError('Invalid rating')
    total=r*n*10
    if not math.isclose(total,round(total),rel_tol=0,abs_tol=1e-6):raise ValueError('Rating total not recoverable in tenths')
    return round(total)

def checked(row):
    if row['kind']!='league' or any(type(row[k]) is not int or row[k]<0 for k in KEY[:-1]+COUNTERS):raise ValueError('Invalid league row')
    if row['player_uid']==0 or row['club_uid']==0 or row['rated_appearances']>row['starts']+row['substitute_appearances']:raise ValueError('Invalid row identity/count')
    return {**{k:row[k] for k in COUNTERS},'rating_tenths':rating_tenths(row)}

def calendar_candidate(baseline, archived, current, *, prior_year, current_year):
    """Difference of cumulative bucket, NOT proof of chronology/competition.
    Caller must independently establish same-career checkpoints and calendar reset.
    """
    if type(prior_year) is not int or current_year!=prior_year+1 or archived.get('season_year')!=prior_year:raise ValueError('Unexpected archive year')
    if any(tuple(r[k] for k in KEY)!=tuple(baseline[k] for k in KEY) for r in (archived,current)):raise ValueError('Row identity mismatch')
    if baseline.get('season_year') is not None or current.get('season_year') is not None:raise ValueError('Expected active rows')
    if type(archived.get('competition_reference')) is not int or archived['competition_reference']<=0:raise ValueError('Missing archive reference')
    a,b,c=map(checked,(baseline,archived,current)); delta={k:b[k]-a[k] for k in a}
    for r in (delta,):
        if any(v<0 for v in r.values()) or r['rated_appearances']>r['starts']+r['substitute_appearances'] or not 10*r['rated_appearances']<=r['rating_tenths']<=100*r['rated_appearances']:raise ValueError('Invalid cumulative difference')
    total={k:delta[k]+c[k] for k in delta}
    return dict(status='CUMULATIVE_LEAGUE_BUCKET_CANDIDATE_ONLY',prior_remainder=delta,current=c,combined=total,appearances=total['starts']+total['substitute_appearances'],average_rating=total['rating_tenths']/(10*total['rated_appearances']) if total['rated_appearances'] else None,competition_reference_candidate=archived['competition_reference'],period_verified=False,division_verified=False,**FLAGS)

def single(rows,uid,year=None):
    found=[r for r in rows if r['player_uid']==uid and r.get('season_year')==year]
    if len(found)!=1:raise ValueError('Missing or ambiguous sample row')
    return found[0]

def compare_sample(row,ui):
    checked(row)
    observed=dict(appearances=row['starts']+row['substitute_appearances'],rating=str(Decimal(str(row['average_rating'])).quantize(Decimal('.01'),rounding=ROUND_HALF_UP)),assists=row['assists'])
    if 'goals' in ui:observed['goals']=row['goals']
    return dict(observed=observed,ui=ui,match=observed==ui)

def audit_runs(rows,names):
    latest_run(rows) # validate entire stream, including contiguity and flags
    index=defaultdict(list)
    for name in names:index[name_hash(name)].append(name)
    groups=defaultdict(list)
    for r in rows:groups[r['run']].append(r)
    results=[]
    for g in groups.values():
        ops,mirrors,complete=parse_operations(g)
        for op in ops:
            h=op['observed_name_hashes']; matches=index.get(h[0],[]) if len(h)==1 else []
            op['known_name_candidate']=matches[0] if len(matches)==1 else None
        results.append(dict(run=g[0]['run'],pid=g[0]['pid'],event_count=len(g),complete=complete,blocked=g[0]['kind']=='OBSERVER_BLOCKED',mirrors=mirrors,operations=ops))
    return dict(events=len(rows),runs=results,counts=dict(Counter(r['kind'] for r in rows)),completed_operations=sum(len(r['operations']) for r in results),mirrors=sum(r['mirrors'] for r in results),**FLAGS)

def calendar_samples(old,cur,club,reference,prior_year,current_year):
    # Sample rows only: no assumption that absent rows mean zero.
    def index(rows):
        result=defaultdict(list)
        for r in rows:
            if r['club_uid']==club:result[tuple(r[k] for k in KEY)].append(r)
        return result
    a=index(old['current']['examples']); b=index([r for r in cur['history']['examples'] if r['season_year']==prior_year and r['competition_reference']==reference]); c=index(cur['current']['examples'])
    result=[]; held=Counter()
    for key in sorted(a.keys()|b.keys()|c.keys()):
        if any(len(x.get(key,()))!=1 for x in (a,b,c)):
            held['MISSING_OR_AMBIGUOUS_SAMPLE']+=1;continue
        try:
            candidate=calendar_candidate(a[key][0],b[key][0],c[key][0],prior_year=prior_year,current_year=current_year)
        except ValueError:
            held['INVALID_CUMULATIVE_DIFFERENCE']+=1;continue
        result.append(dict(player_uid=key[0],player_name=c[key][0]['player_name'],**candidate))
    return dict(rows=result,held=dict(held),complete_population=False,period_verified=False,division_verified=False,**FLAGS)

def build(old,cur,ui,rows,configuration):
    if old['sha']!=ui['baseline_sha'] or cur['sha']!=ui['checkpoint_sha'] or cur['game_date']!=ui['date'] or old['build']!=cur['build'] or cur['build']!=ui['build']:raise ValueError('UI sample checkpoint mismatch')
    source=configuration[cur['sha']]; by_key={(r['nation_code'],r['sex']):r for r in source}
    if len(by_key)!=len(source) or len(ui['settings'])!=len(source):raise ValueError('Settings count mismatch')
    settings=[];seen=set()
    for r in ui['settings']:
        key=(r['nation_code'],r['sex']); s=by_key[key]
        if key in seen or s['division_label']!=r['division_label'] or s['raw_values'][0]!=r['levels']-1:raise ValueError('Selection mismatch')
        seen.add(key);settings.append(dict(r,raw_values=s['raw_values'],depth_matches_sample=True))
    checks=[]
    for item in ui['players']:
        row=single(cur[item['section']]['examples'],item['uid'],item.get('archive_year'))
        checks.append(dict(name=row['player_name'],**compare_sample(row,item['stats'])))
    uid=19270227
    delta=calendar_candidate(single(old['current']['examples'],uid),single(cur['history']['examples'],uid,2027),single(cur['current']['examples'],uid),prior_year=2027,current_year=2028)
    return dict(status='UI_SAMPLE_CONTRAST_ONLY',settings=settings,checks=checks,calendar_example=delta,flamengo_samples=calendar_samples(old,cur,322,124,2027,2028),trace=audit_runs(rows,ui['known_names']),automatic_division_detection=False,annual_stats_verified=False,**FLAGS)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('old',type=Path);p.add_argument('current',type=Path);p.add_argument('ui',type=Path);p.add_argument('trace',type=Path);p.add_argument('configuration',type=Path);p.add_argument('out',type=Path);a=p.parse_args()
    def load(f):return json.loads(f.read_text(encoding='utf-8-sig'))
    report=build(load(a.old),load(a.current),load(a.ui),[json.loads(l) for l in a.trace.read_text(encoding='utf-8-sig').splitlines() if l.strip()],load(a.configuration))
    with a.out.open('x',encoding='utf-8') as f:json.dump(report,f,indent=2,ensure_ascii=False,allow_nan=False)
if __name__=='__main__':main()
