"""Read-only annual league-bucket diagnostics for selected club/competition candidates.
Calendar evidence selects one of three arithmetic paths. A league bucket is not
proof of individual match chronology or exclusive competition attribution.
"""
import argparse
from collections import Counter, defaultdict
import datetime as dt
import json
from pathlib import Path
from diagnosticar_contraste_ui import checked, calendar_candidate, KEY, FLAGS


FIRST_SEASON = 'FIRST_OBSERVED_COMPLETE_SEASON_ONLY'


def first_season_window(report):
    """Explicit, short first-cycle contract; no implied full-year coverage."""
    start,end=map(dt.date.fromisoformat,(report['start'],report['end']))
    policy=report.get('first_season_window')
    if policy is None:
        return False
    if not isinstance(policy,dict) or set(policy)!={'policy','reference_date','due_date'} or policy['policy']!=FIRST_SEASON:
        raise ValueError('INVALID_FIRST_SEASON_WINDOW')
    ref,due=map(dt.date.fromisoformat,(policy['reference_date'],policy['due_date']))
    if not (ref==start and due.replace(year=due.year-1)<=start<due<=end and end.year==due.year and 0<(end-start).days<365):
        raise ValueError('INVALID_FIRST_SEASON_WINDOW')
    return True


def plan_calendar(report, reference):
    start,end=map(dt.date.fromisoformat,(report['start'],report['end']))
    short=first_season_window(report)
    if not start<end or not (short or 365<=(end-start).days<=366):raise ValueError('Annual window required')
    rows=[g for g in report['groups'] if g['competition']==reference]
    if not rows or len({g['season'] for g in rows})!=len(rows):raise ValueError('Missing or duplicate season')
    if any(g['issues'] or g['played_on_start'] or g['played_on_end'] or g['played_undated'] or g['played_after_end'] for g in rows):raise ValueError('Unresolved boundary or fixture issue')
    active=sorted((g for g in rows if g['played_strictly_inside']),key=lambda g:g['season'])
    if not active or not all(g['all_stage_links_candidate'] for g in active):raise ValueError('Missing linked calendar evidence')
    ids={g['database_id_candidate'] for g in active}
    personal = short and reference in report.get('personal_first_season_refs', [])
    if len(ids)!=1 or (None in ids and not personal) or len({g['nation_code'] for g in active})!=1:raise ValueError('Ambiguous competition candidate')
    first,last=active[0],active[-1]
    if len(active)==1 and start<dt.date.fromisoformat(first['first'])<=dt.date.fromisoformat(first['last'])<end and first['played']==first['fixtures']==first['played_strictly_inside']:
        mode='COMPLETE_SEASON_BUCKET_CANDIDATE'
    elif not short and len(active)==2 and first['played']==first['fixtures'] and first['played_before_start']+first['played_strictly_inside']==first['played'] and last['played_strictly_inside']==last['played'] and first['season']+1==last['season'] and dt.date.fromisoformat(first['first'])<start<dt.date.fromisoformat(first['last'])<dt.date.fromisoformat(last['first'])<end<=dt.date.fromisoformat(last['last']):
        mode='ROLLOVER_BUCKET_CANDIDATE'
    else:raise ValueError('Unresolved calendar shape')
    return dict(mode=mode,reference=reference,seasons=[g['season'] for g in active],played_inside=sum(g['played_strictly_inside'] for g in active),division_verified=False,period_verified=False,**({'first_season_only':True} if short else {}))


def grouped(rows,club):
    result=defaultdict(list)
    for r in rows:
        if r['club_uid']==club and r['team_slot']==0 and r['kind']=='league':result[tuple(r[k] for k in KEY)].append(r)
    return result


def positive(row):
    return any(row[k] for k in ('starts','substitute_appearances','minutes','rated_appearances','goals','assists'))


def summary_row(row,source):
    totals=checked(row); n=totals['rated_appearances']
    return dict(source=source,combined=totals,appearances=totals['starts']+totals['substitute_appearances'],average_rating=totals['rating_tenths']/(10*n) if n else None)


def club_report(old,cur,calendar,club,reference):
    if old['build']!=cur['build'] or cur['build']!=calendar['build'] or old['game_date']!=calendar['start'] or cur['game_date']!=calendar['end'] or cur['sha']!=calendar['sha'] or old['sha']==cur['sha']:
        raise ValueError('Checkpoint mismatch')
    if club not in old['clubs'] or club not in cur['clubs']:raise ValueError('Club not read in both checkpoints')
    plan=plan_calendar(calendar,reference); years=plan['seasons']; year=years[0]
    a=grouped(old['current'],club); b=grouped(cur['current'],club)
    # Inspect every archived row in the candidate years; never hide a competing
    # reference or choose one of several rows merely because its counts fit.
    h=grouped([r for r in cur['history'] if r['season_year'] in years],club)
    keys=set(a)|set(b)|set(h); held=Counter(); sources=Counter(); output=[]
    for k in sorted(keys):
        ar,br,hr=a[k],b[k],h[k]
        if len(ar)!=1 or len(br)!=1:
            held['MISSING_OR_AMBIGUOUS_ACTIVE_CHECKPOINT']+=1;continue
        prior,current=ar[0],br[0]
        if prior.get('player_name')!=current.get('player_name') or any(r.get('player_name')!=current.get('player_name') for r in hr):
            held['PLAYER_NAME_CHANGED_OR_AMBIGUOUS']+=1;continue
        try:
            checked(prior);checked(current)
            if plan.get('first_season_only') and positive(prior):
                held['FIRST_SEASON_BASELINE_ACTIVITY']+=1;continue
            if any(r['competition_reference']!=reference for r in hr):
                held['OTHER_ARCHIVE_REFERENCE']+=1;continue
            if plan['mode']=='ROLLOVER_BUCKET_CANDIDATE':
                archived=[r for r in hr if r['season_year']==year]
                if len(archived)!=1 or any(r['season_year']!=year for r in hr):
                    held['AMBIGUOUS_OR_MISSING_ROLLOVER_ARCHIVE']+=1;continue
                result=calendar_candidate(prior,archived[0],current,prior_year=year,current_year=years[1]);result['source']='ARCHIVE_MINUS_BASELINE_PLUS_ACTIVE'
            elif len(hr)>1 or (hr and positive(current)):
                held['ACTIVE_ARCHIVE_OVERLAP']+=1;continue
            elif hr:
                result=summary_row(hr[0],'ARCHIVE_WITH_ZERO_ACTIVE')
            else:
                if not positive(current):held['NO_POSITIVE_BUCKET']+=1;continue
                result=summary_row(current,'ACTIVE_COMPLETE_SEASON_CANDIDATE')
            if not result['appearances']:
                held['NO_POSITIVE_BUCKET']+=1;continue
            result.update(player_uid=k[0],player_name=current['player_name'],club_uid=club,competition_reference_candidate=reference,period_verified=False,division_verified=False,**FLAGS)
            output.append(result);sources[result['source']]+=1
        except (ValueError,TypeError,KeyError):held['INVALID_COUNTER_OR_RATING']+=1
    assert len(output)+sum(held.values())==len(keys)
    return dict(club_uid=club,plan=plan,examined=len(keys),candidate_count=len(output),sources=dict(sources),held=dict(held),rows=output,period_verified=False,division_verified=False,**FLAGS)


def build(old,cur,calendar,clubs):
    if len({c for c,_ in clubs})!=len(clubs):raise ValueError('Club repeated')
    return dict(status='ANNUAL_LEAGUE_BUCKET_DIAGNOSTIC_ONLY',baseline=old['sha'],checkpoint=cur['sha'],window=[old['game_date'],cur['game_date']],clubs=[club_report(old,cur,calendar,c,r) for c,r in clubs],period_verified=False,division_verified=False,**FLAGS)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('old',type=Path);p.add_argument('current',type=Path);p.add_argument('calendar',type=Path);p.add_argument('output',type=Path);p.add_argument('club_reference',nargs='+',help='club UID:competition reference')
    a=p.parse_args();load=lambda x:json.loads(x.read_text(encoding='utf-8-sig'))
    if a.output.exists() or a.output.suffix.lower()!='.json':p.error('New JSON output required')
    r=build(load(a.old),load(a.current),load(a.calendar),[tuple(map(int,x.split(':'))) for x in a.club_reference]);
    with a.output.open('x') as f:json.dump(r,f,ensure_ascii=False,indent=2,allow_nan=False)
