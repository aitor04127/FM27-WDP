"""Read-only cross-check of retained individual appearances and archived annual candidates.
Never add the two sources, infer competition names, or certify annual coverage.
"""
import argparse
from collections import Counter, defaultdict
from datetime import date
import json
from pathlib import Path

from auditar_partidos_fechados import BASE, CALENDAR, MAPPING, PREVIEW, load, sha, identity_lookup, historical_scope
from diagnosticar_oficiales import OFFICIAL, FIELDS, add, check_totals

LEAGUE = 'DECLARED_LEAGUE_CANDIDATE'
UNKNOWN = 'UNCLASSIFIED'


def first_team(r):
    return r['slot'] == r['opponent_slot'] == 0


def totals(rows):
    return add(*(r['counters'] for r in rows))


def strict_totals(t):
    if set(t) != set(FIELDS):
        raise ValueError('INVALID_COUNTER_FIELDS')
    return check_totals(t)


def relation(retained, candidate):
    """An exact arithmetic match is evidence only, not a coverage proof."""
    strict_totals(retained); strict_totals(candidate)
    excess = [k for k in FIELDS if retained[k] > candidate[k]]
    return dict(status='COUNTER_EXCESS' if excess else 'EXACT_COUNTERS_ONLY' if retained == candidate else 'PARTIAL_COUNTERS_ONLY',
                excess_fields=excess, retained=retained, candidate=candidate,
                difference={k:candidate[k]-retained[k] for k in FIELDS})


def audit(dated, replay, old, cur, calendar, mapping, preview):
    pair = old['sha'], cur['sha'], [old['game_date'],cur['game_date']]
    for r, status in ((dated,'RETAINED_MATCH_AUDIT_ONLY'),(replay,'OFFICIAL_MOTOR_REPLAY_ONLY')):
        if ((r['baseline'],r['checkpoint'],r['window']) != pair or r['status'] != status
                or r.get('write_authorized') is not False or type(r.get('game_writes')) is not int or r['game_writes'] != 0):
            raise ValueError('SOURCE_PAIR_OR_SCOPE_MISMATCH')
    if dated['build'] != cur['build'] or old['build'] != cur['build'] or old['sha'] == cur['sha']:
        raise ValueError('BUILD_OR_PAIR_MISMATCH')
    if any(dated.get(k) is not False for k in ('complete_annual_coverage','period_verified','division_verified','native_save_identity_verified')):
        raise ValueError('UNEXPECTED_DATED_AUTHORIZATION')
    start,end=map(date.fromisoformat,pair[2]); declared=historical_scope(mapping,old,cur,calendar,preview)
    if dated['declared_reference_seasons'] != [list(x) for x in sorted(declared)]:
        raise ValueError('DECLARATION_MISMATCH')
    players={uid:(name,mover) for uid,name,mover in identity_lookup(old,cur).values()}
    candidates={}
    for r in replay['bound_rows']:
        uid=r['uid']
        if (type(uid) is not int or uid in candidates or uid not in players or r['name']!=players[uid][0]
                or players[uid][1] or r['season']!=end.year or r.get('write_authorized') is not False
                or type(r['club_uid']) is not int or r['club_uid']<=0 or type(r['competition']) is not int
                or set(r['by_kind'])!=set(OFFICIAL)):
            raise ValueError('INVALID_REPLAY_CANDIDATE')
        if add(*(strict_totals(v) for v in r['by_kind'].values()))!=strict_totals(r['combined']):
            raise ValueError('REPLAY_TOTAL_MISMATCH')
        candidates[uid]=r
    groups=defaultdict(list); unknown=defaultdict(list); months=Counter(); categories=Counter(); joins=Counter(); days=set(); fixtures=set()
    for r in dated['rows']:
        uid=r['uid']; day=date.fromisoformat(r['date']); k=(uid,day)
        if (type(uid) is not int or uid not in players or r['mover'] is not players[uid][1]
                or not start<day<end or k in days or r['team']==r['opponent_team']):
            raise ValueError('INVALID_OR_DUPLICATE_APPEARANCE')
        if (any(type(r[k]) is not int or r[k]<0 for k in ('stage','reference','team','opponent_team','slot','opponent_slot'))
                or any(type(r[k]) is not int or r[k]<=0 for k in ('club','opponent_club'))
                or (r['season'] is not None and type(r['season']) is not int)
                or r['reference'] in (65535,4294967295) or r['reference_join'] not in ('COMPETITION','STAGE','BOTH')):
            raise ValueError('INVALID_APPEARANCE_REFERENCE')
        expected=LEAGUE if (r['reference'],r['season']) in declared and first_team(r) else UNKNOWN
        t=strict_totals(r['counters'])
        if r['category']!=expected or t['starts']+t['substitute_appearances']!=1 or not 1<=t['minutes']<=130:
            raise ValueError('INVALID_APPEARANCE_CATEGORY_OR_COUNTERS')
        days.add(k); groups[uid].append(r); months[r['date'][:7]]+=1; categories[expected]+=1; joins[r['reference_join']]+=1
        fixtures.add((day,r['stage'],r['reference'],tuple(sorted((r['team'],r['opponent_team'])))))
        if expected==UNKNOWN:unknown[r['reference'],r['season']].append(r)
    held=dated['held']
    if (any(type(v) is not int or v<0 for v in held.values()) or len(days)!=dated['matched_rows']
            or len(days)+sum(held.values())!=dated['coverage']['linked_rows_in_window']
            or dated['coverage']['reader_rows']<dated['coverage']['linked_rows_in_window']
            or categories[LEAGUE]!=dated['declared_league_rows'] or categories[UNKNOWN]!=dated['unclassified_rows']
            or dict(joins)!=dated['join_modes']):
        raise ValueError('DATED_SUMMARY_MISMATCH')
    # Compare only the same UID, club and declared league. Unknown rows cannot be assigned
    # to cups, continentals or friendlies just because their counters fit.
    comparison=[]; league_states=Counter(); other_states=Counter()
    for uid in sorted(groups.keys() & candidates.keys()):
        r=candidates[uid]; rs=groups[uid]
        league=[x for x in rs if first_team(x) and x['club']==r['club_uid'] and x['reference']==r['competition'] and x['category']==LEAGUE]
        other=[x for x in rs if first_team(x) and x['club']==r['club_uid'] and x['category']==UNKNOWN]
        outside=[x for x in rs if x not in league and x not in other]
        a=relation(totals(league),r['by_kind']['league']) if league else None
        b=relation(totals(other),add(r['by_kind']['cup'],r['by_kind']['continental'])) if other else None
        if a:league_states[a['status']]+=1
        if b:other_states[b['status']]+=1
        comparison.append(dict(uid=uid,club=r['club_uid'],league_reference=r['competition'],league_rows=len(league),league=a,
                               unclassified_first_team_rows=len(other),cup_plus_continental_capacity_only=b,
                               other_rows_not_compared=len(outside),coverage_verified=False,write_authorized=False))
    # Preserve structural hints from the exact calendar, but no names/categories are inferred.
    context=defaultdict(list)
    for g in calendar['groups']:context[g['competition'],g['season']].append(g)
    unknown_summary=[]
    for (ref,season),rs in sorted(unknown.items(),key=lambda x:repr(x[0])):
        cs=context[ref,season]; g=cs[0] if len(cs)==1 else None
        unknown_summary.append(dict(reference=ref,season=season,rows=len(rs),first_team_rows=sum(map(first_team,rs)),
            stages=sorted({x['stage'] for x in rs}), calendar_context_status='UNIQUE_ARCHIVED_GROUP' if g else 'AMBIGUOUS_ARCHIVED_GROUP' if cs else 'NO_ARCHIVED_GROUP',
            calendar_context={k:g[k] for k in ('nation_code','database_id_candidate','teams','fixtures','stage_count','exact_table_memberships','club_examples')} if g else None,
            category=UNKNOWN,category_verified=False))
    mover_groups={u:rs for u,rs in groups.items() if players[u][1]}
    multi={u:rs for u,rs in mover_groups.items() if len({x['club'] for x in rs})>1}
    if len(mover_groups)!=dated['movers_with_matches'] or len(multi)!=dated['movers_with_multiple_clubs']:
        raise ValueError('MOVER_SUMMARY_MISMATCH')
    mobility=[]
    for uid,rs in sorted(multi.items()):
        clubs=[]
        for club in sorted({x['club'] for x in rs}):
            cr=[x for x in rs if x['club']==club]; lr=[x for x in cr if x['category']==LEAGUE]; ur=[x for x in cr if x['category']==UNKNOWN]
            clubs.append(dict(club=club,first=min(x['date'] for x in cr),last=max(x['date'] for x in cr),
                              league_candidate_rows=len(lr),league_candidate_counters=totals(lr),unclassified_rows=len(ur),unclassified_counters=totals(ur)))
        mobility.append(dict(uid=uid,clubs=clubs,annual_stints_verified=False,write_authorized=False))
    return dict(status='DATED_VS_ANNUAL_CANDIDATES_ONLY',baseline=pair[0],checkpoint=pair[1],window=pair[2],
                rows=len(days),distinct_players=len(groups),distinct_fixture_keys=len(fixtures),months=dict(sorted(months.items())),
                first_team_unclassified_rows=sum(x['first_team_rows'] for x in unknown_summary),
                other_team_unclassified_rows=categories[UNKNOWN]-sum(x['first_team_rows'] for x in unknown_summary),
                annual_candidates=len(candidates),players_with_both_sources=len(comparison),
                league_comparisons=dict(league_states),unclassified_capacity_comparisons=dict(other_states),
                league_minutes_retained=sum(x['league']['retained']['minutes'] for x in comparison if x['league']),
                league_minutes_candidate=sum(x['league']['candidate']['minutes'] for x in comparison if x['league']),
                unknown_references=unknown_summary,comparisons=comparison,multi_club_activity=mobility,
                complete_annual_coverage=False,period_verified=False,division_verified=False,native_save_identity_verified=False,
                write_authorized=False,game_writes=0)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--report',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    if a.output.exists():raise ValueError('OUTPUT_ALREADY_EXISTS')
    h=sha(a.report)
    r=audit(load(a.report),load(BASE/'resultado.json'),load(BASE/'old_players.json'),load(BASE/'current_players.json'),load(CALENDAR),load(MAPPING),load(PREVIEW))
    if sha(a.report)!=h:raise ValueError('REPORT_CHANGED')
    r['source_report_sha256']=h
    with a.output.open('x',encoding='utf-8') as f:json.dump(r,f,ensure_ascii=False,indent=2,allow_nan=False)
    print(json.dumps({k:v for k,v in r.items() if k not in ('comparisons','multi_club_activity','unknown_references')},indent=2))

if __name__=='__main__':main()
