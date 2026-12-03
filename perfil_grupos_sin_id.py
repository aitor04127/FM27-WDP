"""Read-only division-group references using club UIDs and complete table evidence.
The archived labels belong to a declared save pair, not a universal league catalog.
A matching profile is an advisory result, never a selection or write permission.
"""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path

from auditar_niveles_division import audit

FLAGS = dict(division_scope_verified=False, tier_mapping_verified=False,
             native_lineage_verified=False, write_authorized=False, game_writes=0)


def positive_int(x):
    return type(x) is int and x > 0


def group_profile(row, group):
    """Only complete, single-stage round robin and a unique matching final table.
    Local team and competition IDs are used only within one catalog.
    """
    if (row['key'] != f"{group['competition']}:{group['season']}" or
            (row['competition'], row['season']) != (group['competition'], group['season']) or
            row.get('write_authorized') is not False or group.get('write_authorized') is not False or
            row.get('database_id_candidate') != group.get('database_id_candidate') or
            group['stage_count'] != 1 or group['issues'] or not group['all_stage_links_candidate'] or
            not group['double_round_robin_shape'] or group['exact_table_memberships'] != 1 or
            group['played_undated'] or group['played_on_start'] or group['played_on_end'] or
            group['played_after_end']):
        raise ValueError('UNVERIFIED_GROUP_STRUCTURE')
    n = group['teams']
    if (type(n) is not int or n < 4 or len(row['teams']) != n or
            (row['fixture_count'], row['played'], group['fixtures'], group['played']) != (n*(n-1),)*4 or
            (row['first'],row['last']) != (group['first'],group['last'])):
        raise ValueError('INCOMPLETE_GROUP')
    ids, clubs, local_nations = set(), set(), set()
    nation = group['nation_code']
    if not positive_int(nation):
        raise ValueError('MISSING_NATION')
    for t in row['teams']:
        if type(t['team']) is not int or t['team'] < 0 or t['team'] in ids or len(t['clubs']) != 1:
            raise ValueError('AMBIGUOUS_TEAM')
        c=t['clubs'][0]
        if (not positive_int(c['club_uid']) or c['club_uid'] in clubs or c['slot'] != 0 or
                not positive_int(c['nation_id']) or c.get('nation_code',nation)!=nation or
                c.get('gender','MEN')!='MEN'):
            raise ValueError('AMBIGUOUS_CLUB')
        ids.add(t['team']); clubs.add(c['club_uid']); local_nations.add(c['nation_id'])
    if len(local_nations)!=1:
        raise ValueError('MIXED_NATIONS')
    tables=[t for t in row['table_candidates'] if t.get('membership_exact') is True and
            t['team_count']==n and len(t['teams'])==n and
            {x['team'] for x in t['teams']}==ids and all(x['played']==2*(n-1) for x in t['teams'])]
    if len(tables)!=1:
        raise ValueError('MISSING_OR_AMBIGUOUS_TABLE')
    signature=dict(nation_code=nation,season=group['season'],clubs=sorted(clubs),
                   first=group['first'],last=group['last'],fixtures=n*(n-1))
    digest=hashlib.sha256(json.dumps(signature,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    return dict(signature,key=row['key'],database_id_candidate=row.get('database_id_candidate'),
                membership_digest=digest, gender_verified=all(t['clubs'][0].get('gender')=='MEN' for t in row['teams']),**FLAGS)


def profiles(catalog, calendar):
    e=catalog['extraction']
    if ((e['checkpoint'],e['start'],e['end']) != (calendar['sha'],calendar['start'],calendar['end']) or
            catalog.get('write_authorized') is not False or calendar.get('write_authorized') is not False):
        raise ValueError('CATALOG_CHECKPOINT_MISMATCH')
    rows=defaultdict(list); groups=defaultdict(list)
    for r in catalog['catalog']:rows[r['key']].append(r)
    for g in calendar['groups']:groups[f"{g['competition']}:{g['season']}"].append(g)
    result=[]; held={}
    for key,rs in rows.items():
        if len(rs)!=1 or len(groups[key])!=1:
            held[key]='MISSING_OR_DUPLICATED_GROUP';continue
        try:result.append(group_profile(rs[0],groups[key][0]))
        except (ValueError,TypeError,KeyError) as e:held[key]=str(e)
    return result,held


def match(reference, candidates):
    """Exact same-season fingerprint, otherwise overlap for review only.
    No best-score winner, even on a tie; do not infer promotions from overlap.
    """
    same=[r for r in candidates if r['nation_code']==reference['nation_code'] and r['season']==reference['season']]
    exact=[r['key'] for r in same if r['membership_digest']==reference['membership_digest']]
    # Ambiguity of equal club membership matters even when dates differ.
    same_clubs=[r['key'] for r in same if r['clubs']==reference['clubs']]
    adjacent=[]; a=set(reference['clubs'])
    for r in candidates:
        if r['nation_code']!=reference['nation_code'] or abs(r['season']-reference['season'])!=1:continue
        b=set(r['clubs']);common=len(a&b)
        if common*4>=3*max(len(a),len(b)):
            adjacent.append(dict(key=r['key'],common=common,reference_clubs=len(a),candidate_clubs=len(b)))
    status=('EXACT_GROUP_PROFILE_CANDIDATE_ONLY' if len(exact)==len(same_clubs)==1 else
            'AMBIGUOUS_GROUP_PROFILE' if exact or len(same_clubs)>1 else 'NO_EXACT_GROUP_PROFILE')
    return dict(status=status, file_group_candidate=exact[0] if status=='EXACT_GROUP_PROFILE_CANDIDATE_ONLY' else None,
                exact_matches=sorted(exact), same_membership_matches=sorted(same_clubs),
                adjacent_season_review=sorted(adjacent,key=lambda r:r['key']),**FLAGS)


def build_reference_report(catalog,calendar,historical,mapping,settings):
    declared=audit(calendar,historical,mapping,settings)
    all_profiles,held=profiles(catalog,calendar)
    lookup={r['key']:r for r in all_profiles}; refs=[]
    for c in declared['countries']:
        for level in c['levels']:
            for g in level['groups']:
                if g['reusable_database_id_candidate']:continue
                entry=next(r for r in mapping['divisions'] if r['reference']==g['reference'])
                key=f"{entry['reference']}:{entry['season']}"
                if key not in lookup:continue
                p=lookup[key]
                refs.append(dict(label=g['label'],tier=level['tier'],group=g['group'],reference=p,
                                 replay=match(p,all_profiles)))
    return dict(status='DECLARED_GROUP_REFERENCE_AUDIT_ONLY',baseline=mapping['baseline'],checkpoint=calendar['sha'],
                build=calendar['build'],references=refs, missing_id_declared=len(declared['missing_database_ids']),
                exact_replays=sum(r['replay']['status']=='EXACT_GROUP_PROFILE_CANDIDATE_ONLY' for r in refs),
                eligible_catalog_profiles=len(all_profiles),held_catalog_groups=len(held),**FLAGS)


def compare_catalog(reference_report, target_catalog, target_calendar):
    """Use a new catalog only as a candidate, not as evidence of shared career."""
    if (reference_report.get('status')!='DECLARED_GROUP_REFERENCE_AUDIT_ONLY' or
            reference_report.get('write_authorized') is not False or
            target_calendar['build']!=reference_report['build']):
        raise ValueError('REFERENCE_OR_BUILD_MISMATCH')
    candidates,held=profiles(target_catalog,target_calendar)
    results=[dict(label=r['label'],tier=r['tier'],group=r['group'],
                  reference_key=r['reference']['key'],**match(r['reference'],candidates))
             for r in reference_report['references']]
    return dict(status='CROSS_CATALOG_GROUP_ADVISORY_ONLY',reference_sha=reference_report['checkpoint'],
                target_sha=target_calendar['sha'],results=results,eligible_catalog_profiles=len(candidates),
                held_catalog_groups=len(held),same_career_verified=False,**FLAGS)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('catalog','calendar','historical','mapping','settings','output'):p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--compare-catalog',type=Path);p.add_argument('--compare-calendar',type=Path)
    a=p.parse_args(); load=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
    if bool(a.compare_catalog)!=bool(a.compare_calendar):p.error('Both comparison inputs required')
    cal=load(a.calendar); settings=[r for r in load(a.settings)[cal['sha']] if r['sex']=='MALE']
    report=build_reference_report(load(a.catalog),cal,load(a.historical),load(a.mapping),settings)
    if a.compare_catalog:report['comparison']=compare_catalog(report,load(a.compare_catalog),load(a.compare_calendar))
    with a.output.open('x',encoding='utf-8') as f:json.dump(report,f,ensure_ascii=False,indent=2,allow_nan=False)
    print(json.dumps({k:v for k,v in report.items() if k!='references'},indent=2))

if __name__=='__main__':main()
