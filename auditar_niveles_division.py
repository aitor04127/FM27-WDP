"""Audit previously declared tier/group labels against an exact archived save pair.
No inference of tier from league size, country or local ID in another save.
"""
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path
from division_fases import regular_stage
sys.path.insert(0,str(Path(__file__).resolve().parent / "codigo/motor_y_escritores"))
from perfil_alcance_anual import expected_depths


def audit(calendar, historical, mapping, settings):
    pair = historical['extraction']
    if (historical.get('scope_status') != 'USER_DECLARED_EXPERIMENTAL' or
            historical.get('write_authorized') is not False or
            (pair['baseline'], pair['checkpoint'], pair['start'], pair['end']) !=
            (mapping['baseline'], calendar['sha'], calendar['start'], calendar['end']) or
            mapping['checkpoint'] != calendar['sha'] or mapping['build'] != calendar['build']):
        raise ValueError('Historical declaration does not match exact pair')
    depth = expected_depths(settings)
    observed = {r['nation_code']:r['division_label'] for r in calendar['selected_male_settings']}
    if observed != {r['nation_code']:r['division_label'] for r in settings}:
        raise ValueError('Settings mismatch')
    declared = historical['competitions']; entries = mapping['divisions']
    if len({r['reference'] for r in entries}) != len(entries) or {str(r['reference']) for r in entries} != set(declared):
        raise ValueError('Missing or duplicated historical division')
    groups = defaultdict(list); held=[]; occupied=set()
    for r in entries:
        ref,nation,tier,group = (r[k] for k in ('reference','nation_code','tier','group'))
        if (type(tier) is not int or type(group) is not int or tier<1 or group<1 or
                nation not in depth or depth[nation] is None or tier>depth[nation] or
                (nation,tier,group) in occupied or r['label'] != declared[str(ref)]['label']):
            raise ValueError('Invalid or conflicting declared level')
        occupied.add((nation,tier,group))
        rows = [g for g in calendar['groups'] if g['competition']==ref and g['season']==r['season']]
        if len(rows)!=1 or rows[0]['nation_code']!=nation:
            held.append(dict(reference=ref,reason='MISSING_OR_CONFLICTING_CALENDAR'));continue
        g=rows[0]; core=regular_stage(g)
        n=core['teams'] if core else g['teams'] if g['double_round_robin_shape'] and g['stage_count']==1 else None
        if n!=declared[str(ref)]['expected_teams'] or g['issues'] or not g['all_stage_links_candidate']:
            held.append(dict(reference=ref,reason='REGULAR_SHAPE_MISMATCH'));continue
        groups[nation,tier].append(dict(reference=ref,group=group,label=r['label'],
              database_id_candidate=g['database_id_candidate'],regular_teams=n,
              reusable_database_id_candidate=type(g['database_id_candidate']) is int and g['database_id_candidate']>0))
    coverage=[]
    for nation,total in sorted(depth.items()):
        levels=[]
        for tier in range(1,(total or 0)+1):
            rows=sorted(groups[nation,tier],key=lambda r:r['group'])
            declared_groups={r['group'] for r in entries if r['nation_code']==nation and r['tier']==tier}
            complete=bool(declared_groups) and declared_groups=={r['group'] for r in rows}
            levels.append(dict(tier=tier,groups=rows,all_declared_groups_contrasted=complete))
        coverage.append(dict(nation_code=nation,minimum_levels_candidate=total,levels=levels))
    return dict(status='EXACT_PAIR_DECLARED_TIER_AUDIT_ONLY',baseline=mapping['baseline'],checkpoint=calendar['sha'],
        countries=coverage,held=held,declared_references=len(entries),
        matched_references=sum(len(v) for v in groups.values()),
        represented_levels=sum(bool(v) for v in groups.values()),
        represented_countries=len({n for (n,t),v in groups.items() if v}),
        missing_database_ids=sorted(r['reference'] for v in groups.values() for r in v if not r['reusable_database_id_candidate']),
        tier_mapping_verified=False,division_scope_verified=False,write_authorized=False,game_writes=0)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('calendar','historical','mapping','settings','output'):
        p.add_argument('--'+arg,type=Path,required=True)
    a=p.parse_args(); load=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
    calendar=load(a.calendar); settings=load(a.settings)[calendar['sha']]
    result=audit(calendar,load(a.historical),load(a.mapping),[r for r in settings if r['sex']=='MALE'])
    with a.output.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)
    print(json.dumps({k:v for k,v in result.items() if k!='countries'},ensure_ascii=False,indent=2))

if __name__=='__main__':main()
