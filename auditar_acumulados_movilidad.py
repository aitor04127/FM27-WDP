"""Read-only per-club official bucket audit for movers. No complete annual totals or PA."""
import argparse
from collections import Counter, defaultdict
from datetime import date
import json
from pathlib import Path
from auditar_partidos_fechados import BASE, CALENDAR, PREVIEW, MAPPING, E, historical_scope, load
from auditar_movilidad_oficial import unique
from diagnosticar_oficiales import OFFICIAL, aggregate, add, subtract, summarize
from diagnosticar_ventana_liga import plan_calendar
from perfil_grupos_sin_id import profiles

CATALOG = E / "ligas_jugables_20261201_114745_066087.json"


def archive_calendar_candidates(old,cur,calendar,catalog,mapping,preview):
    """Exact-pair table profiles, never choose a division on an ambiguous club."""
    if catalog["extraction"]["baseline"] != old["sha"]:
        raise ValueError("CATALOG_BASELINE_MISMATCH")
    declared=historical_scope(mapping,old,cur,calendar,preview)
    ps,_=profiles(catalog,calendar)
    by_key={r["key"]:r for r in catalog["catalog"]}
    memberships=defaultdict(set)
    for p in ps:
        ref,year=map(int,p["key"].split(":"))
        if (ref,year) not in declared:continue
        for t in by_key[p["key"]]["teams"]:
            memberships[t["clubs"][0]["club_uid"],t["team"]].add((ref,year))
    # Distinct candidate divisions must not overlap even if only one has a usable ID.
    return {k:sorted(v) for k,v in memberships.items()}


def profile_calendar(calendar,ref):
    """Only called after unique same-pair profile membership has been corroborated.

    For missing DB IDs admit a single complete regular season as an arithmetic
    candidate. Do not invent a DB ID or relax the generic calendar gate.
    """
    try:return plan_calendar(calendar,ref)
    except ValueError:pass
    start,end=map(date.fromisoformat,(calendar['start'],calendar['end']))
    groups=[g for g in calendar['groups'] if g['competition']==ref]
    if (not 365<=(end-start).days<=366 or len({g['season'] for g in groups})!=len(groups)
            or any(g['issues'] or g['played_on_start'] or g['played_on_end'] or g['played_undated'] or g['played_after_end'] for g in groups)):
        return None
    active=[g for g in groups if g['played_strictly_inside']]
    if len(active)!=1:return None
    g=active[0]
    if (g['database_id_candidate'] is not None or not g['all_stage_links_candidate'] or g['stage_count']!=1
            or not g['double_round_robin_shape'] or g['exact_table_memberships']!=1
            or not start<date.fromisoformat(g['first'])<=date.fromisoformat(g['last'])<end
            or g['played']!=g['fixtures'] or g['played']!=g['played_strictly_inside']):return None
    return dict(mode='COMPLETE_SEASON_BUCKET_CANDIDATE',reference=ref,seasons=[g['season']],
                played_inside=g['played_strictly_inside'],division_verified=False,period_verified=False,
                identity_scope='EXACT_ARCHIVED_TABLE_PROFILE_ONLY')


def bucket(rows, active):
    if not rows:
        return dict(status='MISSING_BUCKET', by_kind=None)
    try:
        if not active and any(r['competition_reference'] in (65535,4294967295) for r in rows):
            raise ValueError('UNRESOLVED_ARCHIVE_REFERENCE')
        parts,_ = aggregate(rows,active=active)
        return dict(status='BUCKET_CANDIDATE_ONLY', **summarize(parts))
    except (ValueError,TypeError,KeyError) as e:
        return dict(status=str(e) if isinstance(e,ValueError) else 'INVALID_BUCKET',by_kind=None)


def window_candidate(before, after, archive, plan):
    """Use existing arithmetic; missing rows never become zero. No stint proof."""
    if plan is None: raise ValueError('NO_DECLARED_CALENDAR')
    if before['by_kind'] is None or after['by_kind'] is None:
        raise ValueError('MISSING_OR_INVALID_ACTIVE_BUCKET')
    a,b=before['by_kind'],after['by_kind']
    if any(y != plan['seasons'][0] or ref != plan['reference'] for y,ref,_ in archive):
        raise ValueError('OTHER_ARCHIVE_REFERENCE_OR_YEAR')
    if len(archive)>1 or any(x['by_kind'] is None for _,_,x in archive):
        raise ValueError('INVALID_OR_AMBIGUOUS_ARCHIVE')
    if plan['mode']=='ROLLOVER_BUCKET_CANDIDATE':
        if not archive: raise ValueError('MISSING_ARCHIVE')
        h=archive[0][2]['by_kind']
        p={k:add(subtract(h[k],a[k]),b[k]) for k in OFFICIAL}
    elif plan['mode']=='COMPLETE_SEASON_BUCKET_CANDIDATE':
        if archive and any(after['combined'].values()): raise ValueError('ACTIVE_ARCHIVE_OVERLAP')
        p=archive[0][2]['by_kind'] if archive else b
    else: raise ValueError('UNKNOWN_CALENDAR_MODE')
    return summarize(p)


def audit(old,cur,old_stats,cur_stats,calendar,selection,*,catalog=None,mapping=None,preview=None):
    start,end=map(date.fromisoformat,(old['game_date'],cur['game_date']))
    if not 365<=(end-start).days<=366 or old['sha']==cur['sha'] or old['build']!=cur['build']:
        raise ValueError('INVALID_PAIR')
    for p,s in ((old,old_stats),(cur,cur_stats)):
        if any(p[k]!=s[k] for k in ('sha','game_date','build')) or s.get('write_authorized') is not False or type(s.get('game_writes')) is not int or s['game_writes']!=0:
            raise ValueError('CHECKPOINT_MISMATCH')
    if (calendar['sha'],calendar['build'],calendar['start'],calendar['end'])!=(cur['sha'],cur['build'],old['game_date'],cur['game_date']) or calendar.get('write_authorized') is not False:
        raise ValueError('CALENDAR_MISMATCH')
    if len({c for c,r in selection})!=len(selection):raise ValueError('DUPLICATE_CLUB_SELECTION')
    plans={}; plan_cache={}
    for c,r in selection:
        if r not in plan_cache:
            try:plan_cache[r]=plan_calendar(calendar,r)
            except ValueError:plan_cache[r]=None
        plans[c]=plan_cache[r] if c in old_stats['clubs'] and c in cur_stats['clubs'] else None
    if any(x is not None for x in (catalog,mapping,preview)) and not all(x is not None for x in (catalog,mapping,preview)):
        raise ValueError("INCOMPLETE_CATALOG_INPUT")
    hints=archive_calendar_candidates(old,cur,calendar,catalog,mapping,preview) if catalog is not None else {}
    a,b=unique(old['players'],'uid'),unique(cur['players'],'uid')
    movers={u for u in a.keys()&b.keys() if a[u]['birth'] and a[u]['name'] and (a[u]['name'],a[u]['birth'])==(b[u]['name'],b[u]['birth']) and a[u]['team']!=b[u]['team']}
    # Reader IDs are checkpoint-local. Never join them across saves.
    grouped=defaultdict(list); rejected=Counter(); other_slots=set()
    for tag,snap,stats in (('before',old,old_stats),('after',cur,cur_stats)):
        readers=unique(snap['players'],'reader')
        for source,rows in ((tag,stats['current']),('archive_'+tag,stats['history'])):
            for r in rows:
                if r['kind'] not in (*OFFICIAL,'overall'):continue
                if source.startswith('archive') and r.get('season_year') not in range(start.year,end.year+1):continue
                p=readers.get(r['player_uid'])
                if p is None or p['uid'] not in movers:continue
                u=p['uid']
                if p != (a if tag=='before' else b)[u]:
                    rejected['AMBIGUOUS_NATIVE_UID']+=1;continue
                if r['player_name']!=p['name']:
                    rejected['NAME_MISMATCH']+=1;continue
                if type(r['team_slot']) is not int or r['team_slot']<0:
                    rejected['INVALID_SLOT']+=1;continue
                if r['team_slot']!=0:
                    if r['starts']+r['substitute_appearances']>0:other_slots.add(u)
                    continue
                if any(type(r[k]) is not int or r[k]<=0 for k in ('club_uid','team_id')):
                    rejected['INVALID_CLUB_TEAM']+=1;continue
                # Replace only the reader key, retaining the actual club/team and counters.
                if source in ('before','after') and r.get('season_year') is not None:
                    rejected['UNEXPECTED_ACTIVE_YEAR']+=1;continue
                grouped[u,r['club_uid'],r['team_id'],source,r.get('season_year')].append(dict(r,player_uid=u))
    clubs=defaultdict(list); keys=sorted({k[:3] for k in grouped}); reasons=Counter(); states=Counter(); origins=Counter()
    for u,c,t in keys:
        before=bucket(grouped.get((u,c,t,'before',None),[]),True)
        after=bucket(grouped.get((u,c,t,'after',None),[]),True)
        archived={}
        for source in ('archive_before','archive_after'):
            ars=[]
            for year in range(start.year,end.year+1):
                rs=grouped.get((u,c,t,source,year),[])
                if rs:
                    refs={r['competition_reference'] for r in rs}; ref=next(iter(refs)) if len(refs)==1 else None
                    ar=bucket(rs,False); states[ar['status']]+=1
                    ars.append(dict(year=year,reference=ref,**ar))
            archived[source]=ars
        plan=plans.get(c); origin='DECLARED_SELECTION' if plan else 'NO_CALENDAR'
        memberships=hints.get((c,t),[])
        refs=sorted({ref for ref,year in memberships})
        if c not in plans and len(refs)==1:
            ref=refs[0]
            # The profile-only path is never cached as a strict generic plan.
            plan=profile_calendar(calendar,ref)
            if plan and not set(plan['seasons'])<={y for r,y in memberships if r==ref}:plan=None
            origin=('EXACT_ARCHIVED_PROFILE_NO_DB_ID' if plan and plan.get('identity_scope') else 'EXACT_ARCHIVED_TABLE_PROFILE' if plan else 'PROFILE_WITHOUT_SUPPORTED_CALENDAR')
        elif c not in plans and len(refs)>1:
            origin='AMBIGUOUS_ARCHIVED_PROFILE'
        origins[origin]+=1
        ar=[(x['year'],x['reference'],x) for x in archived['archive_after'] if plan is None or x['year'] in plan['seasons']]
        try:
            candidate=window_candidate(before,after,ar,plan)
            status='CLUB_WINDOW_COUNTERS_CANDIDATE_ONLY' if candidate['appearances'] else 'ZERO_COUNTERS_NOT_INACTIVITY_PROOF'
        except (ValueError,TypeError,KeyError) as e:
            candidate=None;status=str(e) if isinstance(e,ValueError) else 'INVALID_WINDOW_BUCKET'
        if status=='NO_DECLARED_CALENDAR':
            status=origin if origin in ('PROFILE_WITHOUT_SUPPORTED_CALENDAR','AMBIGUOUS_ARCHIVED_PROFILE') else 'CLUB_OUTSIDE_SELECTED_CALENDAR' if c not in plans else status
        reasons[status]+=1
        clubs[u].append(dict(club_uid=c,team_id=t,before=before,after=after,archives=archived,calendar=plan,
                             status=status,calendar_origin=origin,archived_reference_candidates=refs,archived_reference_seasons=[list(x) for x in memberships],window_candidate=candidate,period_verified=False,coverage_verified=False))
    rows=[dict(uid=u,old_team=a[u]['team'],current_team=b[u]['team'],reader_id_changed=a[u]['reader']!=b[u]['reader'],
               other_slot_activity=u in other_slots,clubs=clubs[u],annual_total=None,annual_stints_verified=False,write_authorized=False)
          for u in sorted(movers)]
    return dict(status='MOVER_CLUB_BUCKET_AUDIT_ONLY',baseline=old['sha'],checkpoint=cur['sha'],window=[old['game_date'],cur['game_date']],
                movers=len(rows),movers_with_buckets=sum(bool(r['clubs']) for r in rows),reader_id_changes=sum(r['reader_id_changed'] for r in rows),
                club_team_groups=len(keys),distinct_clubs=len({c for _,c,_ in keys}),archive_bucket_states=dict(states),club_window_states=dict(reasons),calendar_origins=dict(origins),rejected_rows=dict(rejected),
                movers_with_multiple_candidate_clubs=sum(len({c['club_uid'] for c in r['clubs'] if c['status']=='CLUB_WINDOW_COUNTERS_CANDIDATE_ONLY'})>1 for r in rows),
                movers_with_positive_window_candidate=sum(any(c['status']=='CLUB_WINDOW_COUNTERS_CANDIDATE_ONLY' for c in r['clubs']) for r in rows),
                annual_stints_verified=0,complete_annual_coverage=False,period_verified=False,division_verified=False,native_save_identity_verified=False,write_authorized=False,game_writes=0,rows=rows)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if a.output.exists():raise ValueError('OUTPUT_ALREADY_EXISTS')
    old,cur,os,cs=(load(BASE/(n+'.json')) for n in ('old_players','current_players','old_stats','current_stats'))
    preview=load(PREVIEW)
    if (preview['origen'],preview['final'],preview['ventana'])!=(old['sha'],cur['sha'],[old['game_date'],cur['game_date']]) or preview.get('write_authorized') is not False:raise ValueError('SELECTION_MISMATCH')
    r=audit(old,cur,os,cs,load(CALENDAR),preview['seleccion'],catalog=load(CATALOG),mapping=load(MAPPING),preview=preview)
    with a.output.open('x',encoding='utf-8') as f:json.dump(r,f,ensure_ascii=False,indent=2,allow_nan=False)
    print(json.dumps({k:v for k,v in r.items() if k!='rows'},indent=2))

if __name__=='__main__':main()
