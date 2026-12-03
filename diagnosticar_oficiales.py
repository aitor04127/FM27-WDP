"""Official club performance candidates, not PA proposals or verified match chronology.
Selected divisions establish eligibility, never the statistical competition filter.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
from diagnosticar_contraste_ui import COUNTERS, rating_tenths, FLAGS
from diagnosticar_ventana_liga import plan_calendar, first_season_window

OFFICIAL=('league','cup','continental')
FIELDS=COUNTERS+('rating_tenths',)
IDENTITY=('player_uid','club_uid','team_id','team_slot')
ZERO=dict.fromkeys(FIELDS,0)


def check_totals(t):
    n=t['rated_appearances']; apps=t['starts']+t['substitute_appearances']
    if any(type(t[k]) is not int or t[k]<0 for k in FIELDS) or n>apps or not 10*n<=t['rating_tenths']<=100*n or (not apps and any(t.values())):
        raise ValueError('INVALID_TOTALS')
    return t


def checked(r):
    if any(type(r[k]) is not int or r[k]<0 for k in IDENTITY) or not r['player_uid'] or not r['club_uid'] or r['team_slot']!=0:
        raise ValueError('INVALID_IDENTITY')
    if r['kind'] not in (*OFFICIAL,'overall'):raise ValueError('NOT_OFFICIAL_BUCKET')
    return check_totals({**{k:r[k] for k in COUNTERS},'rating_tenths':rating_tenths(r)})


def add(*rows):return check_totals({k:sum(r[k] for r in rows) for k in FIELDS})


def subtract(final,base):return check_totals({k:final[k]-base[k] for k in FIELDS})


def aggregate(rows, *, active):
    """One player/team/season. Use disjoint categories; overall is a control only."""
    kinds={}; identities=set(); names=set(); refs=set()
    for r in rows:
        if r['kind'] not in (*OFFICIAL,'overall'):continue
        k=r['kind'];identities.add(tuple(r[k] for k in IDENTITY));names.add(r['player_name'])
        if k in kinds:raise ValueError('DUPLICATE_CATEGORY')
        if active and r.get('season_year') is not None:raise ValueError('NOT_ACTIVE')
        if not active:
            if k=='overall':raise ValueError('UNEXPECTED_ARCHIVE_TOTAL')
            ref=r.get('competition_reference');year=r.get('season_year')
            if type(ref) is not int or ref<=0 or type(year) is not int:raise ValueError('INVALID_ARCHIVE_REFERENCE')
            refs.add((year,ref))
        kinds[k]=checked(r)
    if len(identities)!=1 or len(names)!=1 or not names.pop():raise ValueError('MISSING_OR_MIXED_IDENTITY')
    if not active and len(refs)!=1:raise ValueError('MIXED_ARCHIVE_REFERENCES')
    parts={k:kinds.get(k,ZERO.copy()) for k in OFFICIAL}
    total=add(*parts.values())
    if active and ('overall' not in kinds or kinds['overall']!=total):raise ValueError('OVERALL_MISMATCH_OR_MISSING')
    return parts,total


def summarize(parts):
    t=add(*parts.values()); n=t['rated_appearances']
    return dict(by_kind=parts,combined=t,appearances=t['starts']+t['substitute_appearances'],average_rating=t['rating_tenths']/(10*n) if n else None)


def group(rows,club):
    out=defaultdict(list)
    for r in rows:
        if r['club_uid']==club and r['team_slot']==0 and r['kind'] in (*OFFICIAL,'overall'):
            out[tuple(r[k] for k in IDENTITY)].append(r)
    return out


def report(old,cur,calendar,clubs):
    if old['build']!=cur['build'] or cur['build']!=calendar['build'] or old['game_date']!=calendar['start'] or cur['game_date']!=calendar['end'] or cur['sha']!=calendar['sha'] or old['sha']==cur['sha']:
        raise ValueError('CHECKPOINT_MISMATCH')
    if len({c for c,_ in clubs})!=len(clubs):raise ValueError('DUPLICATE_CLUB')
    out=[]
    # Index once per distinct season window, not the entire population per club.
    by_club_active = []
    for snapshot in (old,cur):
        index=defaultdict(list)
        for r in snapshot['current']:
            if r['kind'] in (*OFFICIAL,'overall') and r['team_slot']==0:
                index[r['club_uid']].append(r)
        by_club_active.append(index)
    history_year=defaultdict(list)
    for r in cur['history']:history_year[r['season_year']].append(r)
    current_activity=defaultdict(set)
    for r in old['current']+cur['current']:
        if r['kind'] in OFFICIAL and r['starts']+r['substitute_appearances']>0:
            current_activity[r['player_uid']].add((r['club_uid'],r['team_id'],r['team_slot']))
    prior_archive_activity=defaultdict(set)
    if first_season_window(calendar):
        for r in old['history']:
            if r['kind'] in OFFICIAL and any(r[k] for k in COUNTERS):
                prior_archive_activity[r['season_year']].add(r['player_uid'])
    window_cache={}
    for club,ref in clubs:
        if club not in old['clubs'] or club not in cur['clubs']:raise ValueError('CLUB_NOT_READ')
        plan=plan_calendar(calendar,ref);years=plan['seasons'];year=years[0]
        key_years=tuple(years)
        if key_years not in window_cache:
            historical=defaultdict(list);activity=defaultdict(set)
            for y in years:
                for r in history_year[y]:
                    if r['kind'] in (*OFFICIAL,'overall') and r['team_slot']==0:
                        historical[r['club_uid']].append(r)
                    if r['kind'] in OFFICIAL and r['starts']+r['substitute_appearances']>0:
                        activity[r['player_uid']].add((r['club_uid'],r['team_id'],r['team_slot']))
            window_cache[key_years]=(historical,activity)
        historical,activity=window_cache[key_years]
        a=group(by_club_active[0][club],club);b=group(by_club_active[1][club],club);h=group(historical[club],club)
        rows=[];held=Counter();keys=set(a)|set(b)|set(h)
        for key in sorted(keys):
            try:
                if not a[key] or not b[key]:raise ValueError('MISSING_ACTIVE_CHECKPOINT')
                if len({r['player_name'] for r in a[key]+b[key]+h[key]})!=1:raise ValueError('NAME_CONFLICT')
                if (current_activity.get(key[0],set()) | activity.get(key[0],set()))-{key[1:]}:raise ValueError('OTHER_TEAM_ACTIVITY')
                ap,at=aggregate(a[key],active=True);bp,bt=aggregate(b[key],active=True)
                if plan.get('first_season_only') and (any(at.values()) or key[0] in prior_archive_activity[year]):raise ValueError('FIRST_SEASON_BASELINE_ACTIVITY')
                hr=h[key]
                if any(r['competition_reference']!=ref or r['season_year']!=year for r in hr):raise ValueError('OTHER_ARCHIVE_REFERENCE_OR_YEAR')
                if plan['mode']=='ROLLOVER_BUCKET_CANDIDATE':
                    if not hr:raise ValueError('MISSING_ARCHIVE')
                    hp,ht=aggregate(hr,active=False)
                    parts={k:add(subtract(hp[k],ap[k]),bp[k]) for k in OFFICIAL};source='ARCHIVE_MINUS_BASELINE_PLUS_ACTIVE'
                elif hr:
                    if any(bt.values()):raise ValueError('ACTIVE_ARCHIVE_OVERLAP')
                    parts,_=aggregate(hr,active=False);source='ARCHIVE_WITH_ZERO_ACTIVE'
                else:
                    parts=bp;source='ACTIVE_COMPLETE_LEAGUE_SEASON_CANDIDATE'
                result=summarize(parts)
                if not result['appearances']:raise ValueError('NO_OFFICIAL_APPEARANCES')
                rows.append(dict(player_uid=key[0],player_name=b[key][0]['player_name'],club_uid=club,source=source,**result,period_verified=False,division_verified=False,**FLAGS))
            except (ValueError,TypeError,KeyError) as e:held[str(e) if isinstance(e,ValueError) else 'INVALID_ROW']+=1
        assert len(rows)+sum(held.values())==len(keys)
        out.append(dict(club_uid=club,plan=plan,examined=len(keys),candidate_count=len(rows),held=dict(held),rows=rows))
    return dict(status='OFFICIAL_CLUB_WINDOW_CANDIDATES_ONLY',window=[old['game_date'],cur['game_date']],baseline=old['sha'],checkpoint=cur['sha'],included=list(OFFICIAL),excluded=['non_competitive','international','calendar_year_overall','calendar_year_international'],overall_use='crosscheck_only',clubs=out,period_verified=False,division_verified=False,**FLAGS)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('old','current','calendar','output'):p.add_argument(k,type=Path)
    p.add_argument('club_reference',nargs='+');a=p.parse_args()
    if a.output.exists() or a.output.suffix.lower()!='.json':p.error('New JSON output required')
    load=lambda f:json.loads(f.read_text(encoding='utf-8-sig'))
    result=report(load(a.old),load(a.current),load(a.calendar),[tuple(map(int,x.split(':'))) for x in a.club_reference])
    with a.output.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)
