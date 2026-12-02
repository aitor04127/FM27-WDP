"""Corroborate annual bucket candidates against the club's own fixture calendar.
A count compatible with fixtures is necessary, never sufficient for attribution.
Historical league-attribution diagnostic only; not a filter on total official club performance.
No PA/CA writes, no automatic selection or verified statistics.
"""
import argparse
from collections import Counter
import datetime as dt
import json
from pathlib import Path
from diagnosticar_ventana_liga import build, plan_calendar
from diagnosticar_contraste_ui import FLAGS, KEY, checked


def fixture_bounds(capture, calendar, club, reference, team):
    if capture['sha']!=calendar['sha'] or capture['build']!=calendar['build'] or capture['game_date']!=calendar['end'] or club not in capture['clubs']:
        raise ValueError('Fixture checkpoint mismatch')
    plan=plan_calendar(calendar,reference)
    start,end=map(dt.date.fromisoformat,(calendar['start'],calendar['end']))
    years=plan['seasons']; all_rows=[r for r in capture['fixtures'] if r['club_uid']==club and r['competition']==reference and r['season'] in years]
    seen=set(); before=Counter(); inside=Counter(); totals=Counter()
    stages={g['season']:{s['stage'] for s in g['stages'] if s['stage_membership_candidate']} for g in calendar['groups'] if g['competition']==reference and g['season'] in years}
    for r in all_rows:
        if r['team']!=team or type(r['home']) is not bool or type(r['played']) is not bool or type(r['opponent']) is not int or r['opponent']==team or r['stage'] not in stages[r['season']] or not r['date']:
            raise ValueError('Unresolved team or fixture identity')
        date=dt.date.fromisoformat(r['date']);key=(r['stage'],r['opponent'],date,r['home'])
        if key in seen:raise ValueError('Duplicate club fixture')
        seen.add(key)
        if not r['played']:continue
        if date in (start,end) or date>end:raise ValueError('Unresolved date boundary')
        totals[r['season']]+=1
        if date<start:before[r['season']]+=1
        else:inside[r['season']]+=1
    if any(not inside[y] for y in years):raise ValueError('Club absent from candidate competition/season')
    return dict(team=team,played_before={str(y):before[y] for y in years},played_inside={str(y):inside[y] for y in years},played_total={str(y):totals[y] for y in years},annual=sum(inside.values()))


def apps(row):
    return row['starts']+row['substitute_appearances']


def report(old,cur,calendar,capture,clubs):
    raw=build(old,cur,calendar,clubs); results=[]
    for c in raw['clubs']:
        club=c['club_uid']; ref=c['plan']['reference']; years=c['plan']['seasons']
        teams={r['team_id'] for r in cur['current'] if r['club_uid']==club and r['team_slot']==0 and r['kind']=='league'}
        if len(teams)!=1:raise ValueError('Ambiguous current first-team ID')
        team=next(iter(teams)); bounds=fixture_bounds(capture,calendar,club,ref,team)
        held=Counter(c['held']); rows=[]
        for r in c['rows']:
            status='COUNT_COMPATIBLE_NOT_VERIFIED'; issues=[]
            if r['appearances']>bounds['annual']:issues.append('ANNUAL_COUNT_EXCEEDS_CLUB_FIXTURES')
            if c['plan']['mode']=='ROLLOVER_BUCKET_CANDIDATE':
                y,z=map(str,years)
                if apps(r['prior_remainder'])>bounds['played_inside'][y]:issues.append('PRIOR_REMAINDER_EXCEEDS_CLUB_FIXTURES')
                if apps(r['current'])>bounds['played_inside'][z]:issues.append('CURRENT_COUNT_EXCEEDS_CLUB_FIXTURES')
                key=(r['player_uid'],club,team,0,'league')
                baselines=[q for q in old['current'] if tuple(q[k] for k in KEY)==key]
                archives=[q for q in cur['history'] if tuple(q[k] for k in KEY)==key and q['season_year']==years[0] and q['competition_reference']==ref]
                if len(baselines)!=1 or len(archives)!=1:raise ValueError('Unexpected missing or ambiguous cumulative source')
                if apps(checked(baselines[0]))>bounds['played_before'][y]:issues.append('BASELINE_COUNT_EXCEEDS_CLUB_FIXTURES')
                if apps(checked(archives[0]))>bounds['played_total'][y]:issues.append('ARCHIVE_COUNT_EXCEEDS_CLUB_FIXTURES')
            if issues:status='HOLD_COUNT_CONTRADICTION';held[status]+=1
            rows.append(dict(r,fixture_status=status,fixture_issues=issues,**{'period_verified':False,'division_verified':False}))
        compatible=sum(r['fixture_status']=='COUNT_COMPATIBLE_NOT_VERIFIED' for r in rows)
        assert compatible+sum(held.values())==c['examined']
        results.append(dict(club_uid=club,competition_reference_candidate=ref,plan=c['plan'],bounds=bounds,examined=c['examined'],compatible=compatible,held=dict(held),rows=rows,period_verified=False,division_verified=False,**FLAGS))
    return dict(status='CLUB_FIXTURE_BOUND_DIAGNOSTIC_ONLY',baseline=raw['baseline'],checkpoint=raw['checkpoint'],window=raw['window'],clubs=results,period_verified=False,division_verified=False,**FLAGS)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('old','current','calendar','fixtures','output'):p.add_argument(arg,type=Path)
    p.add_argument('club_reference',nargs='+');a=p.parse_args()
    if a.output.exists() or a.output.suffix.lower()!='.json':p.error('New JSON output required')
    load=lambda f:json.loads(f.read_text(encoding='utf-8-sig'))
    result=report(load(a.old),load(a.current),load(a.calendar),load(a.fixtures),[tuple(map(int,x.split(':'))) for x in a.club_reference])
    with a.output.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)
