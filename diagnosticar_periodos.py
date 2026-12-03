"""Read-only per-stage calendar evidence; never infer selected depth or player statistics.
The interior window excludes both dates; matches on either boundary are reported
separately because date-only captures do not establish the intra-day cutoff.
"""
import argparse
from collections import Counter, defaultdict
from itertools import combinations
import datetime as dt
import json
from pathlib import Path
import warnings
from diagnosticar_identidad_disco import FLAGS, SAVE_BUILD, sha_file
from alcance_seleccionado import classify_group, selected_male_settings
from alcance_resumen import read_summary


def phase_report(fixtures, table_sets, start, end):
    if not start < end or not fixtures:
        raise ValueError('Ventana o calendario vacio')
    teams = {f[k] for f in fixtures for k in ('home', 'away')}
    dates = [dt.date.fromisoformat(f['date']) if f['date'] else None for f in fixtures]
    valid = all(type(t) is int and t >= 0 for t in teams) and all(
        f['home'] != f['away'] and type(f['played']) is bool for f in fixtures)
    keys = [(f['home'], f['away'], f['date']) for f in fixtures]
    pairs = Counter((f['home'], f['away']) for f in fixtures)
    played = [d for f,d in zip(fixtures, dates) if f['played'] is True]
    issues = []
    if not valid: issues.append('INVALID_FIXTURE')
    if None in dates: issues.append('UNDATED_FIXTURE')
    if len(set(keys)) != len(keys): issues.append('DUPLICATE_FIXTURE_CANDIDATE')
    if any(d is not None and d > end for d in played): issues.append('FUTURE_PLAYED')
    # Full double round robin describes a shape only, never competition selection.
    full = valid and len(teams) >= 4 and len(pairs) == len(teams)*(len(teams)-1) and set(pairs.values()) == {1}
    return dict(teams=len(teams), fixtures=len(fixtures), played=len(played),
        first=min((d.isoformat() for d in dates if d is not None),default=None),
        last=max((d.isoformat() for d in dates if d is not None),default=None),
        played_before_start=sum(d is not None and d < start for d in played),
        played_on_start=played.count(start),
        played_strictly_inside=sum(d is not None and start < d < end for d in played),
        played_on_end=played.count(end),
        played_after_end=sum(d is not None and d > end for d in played),
        played_undated=played.count(None),
        exact_table_memberships=sum(teams == set(t) for t in table_sets),
        double_round_robin_shape=full and not issues, issues=issues,
        period_player_stats_verified=False, division_verified=False, write_authorized=False)


def split_shape(phases, reports):
    """Detect one full main phase and two complete, later disjoint halves.
    Other stages are deliberately separated; do not infer they count as league games.
    """
    maps = {s:{f[k] for f in fs for k in ('home','away')} for s,fs in phases.items()}
    all_teams = set().union(*maps.values())
    good = [p for p in reports if p['double_round_robin_shape'] and p['stage_membership_candidate']]
    candidates = []
    for main in good:
        m=maps[main['stage']]
        if m!=all_teams or len(m)<8 or len(m)%2: continue
        halves=[p for p in good if p['stage']!=main['stage'] and p['teams']*2==len(m) and p['first']>main['last']]
        for a,b in combinations(halves,2):
            x,y=maps[a['stage']],maps[b['stage']]
            if not x&y and x|y==m:
                core=[main['stage'],a['stage'],b['stage']]
                candidates.append(dict(main_stage=core[0],split_stages=core[1:],
                    main_fixtures=main['fixtures'],split_fixtures=a['fixtures']+b['fixtures'],
                    other_stages=[p['stage'] for p in reports if p['stage'] not in core],
                    other_fixtures=sum(p['fixtures'] for p in reports if p['stage'] not in core)))
    if len(candidates)==1:
        return dict(status='SPLIT_SHAPE_CANDIDATE',**candidates[0],division_verified=False)
    return dict(status='AMBIGUOUS_SPLIT_SHAPE' if candidates else 'NO_SPLIT_SHAPE',division_verified=False)


def analyze(settings, teams, fixtures, tables, comps, start, end):
    selected = selected_male_settings(settings)
    nations = {r['nation_code'] for r in selected}
    groups = defaultdict(list); table_sets = defaultdict(list)
    for t in tables: table_sets[t['comp']].append(t['teams'])
    for f in fixtures:
        if type(f['comp']) is int and f['comp'] >= 0 and f['comp'] not in (65535,4294967295) and type(f['season']) is int:
            groups[f['comp'], f['season']].append(f)
    report = []
    for (comp, season), fs in sorted(groups.items()):
        ids = {f[k] for f in fs for k in ('home','away')}
        status, nation = classify_group(ids, teams, nations)
        if status != 'CANDIDATE_DIVISION_UNVERIFIED': continue
        meta = comps.get(comp, {})
        phases = defaultdict(list)
        for f in fs: phases[f['stage']].append(f)
        expected = set(meta.get('stage_ids', []))
        stage_reports = []
        for stage, sf in sorted(phases.items(), key=lambda x:(x[0] is None,x[0] or 0)):
            p = phase_report(sf, table_sets[comp], start, end)
            p.update(stage=stage, stage_membership_candidate=type(stage) is int and stage in expected)
            stage_reports.append(p)
        p = phase_report(fs, table_sets[comp], start, end)
        # Do not silently drop fixtures in an unresolved stage.
        p.update(competition=comp, season=season, nation_code=nation,
                 database_id_candidate=meta.get('database_id'),
                 stage_count=len(stage_reports), stages=stage_reports,
                 split_shape=split_shape(phases, stage_reports),
                 all_stage_links_candidate=all(s['stage_membership_candidate'] for s in stage_reports),
                 club_examples=sorted({teams[t][0]['name'] for t in ids})[:6])
        report.append(p)
    return dict(status='CALENDAR_PHASE_EVIDENCE_ONLY',start=start.isoformat(),end=end.isoformat(),
                selected_male_settings=selected,groups=report,
                automatic_division_detection=False,period_player_stats_verified=False,**FLAGS)


def capture(path, start):
    import fmsave
    path=Path(path); before,_=sha_file(path)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        settings=read_summary(path)
        with fmsave.open(path,strict=True) as s:
            if s.info.game!='FM27' or s.info.build!=SAVE_BUILD or not s.info.game_date:
                raise ValueError('Build o fecha incompatible')
            end=s.info.game_date
            pairs=[(n.nation_id,n.database_id) for n in s.nations()]
            nation_map=dict(pairs)
            if len(nation_map)!=len(pairs) or len(set(nation_map.values()))!=len(pairs):
                raise ValueError('Mapa de paises ambiguo')
            if not {r['nation_code'] for r in settings} <= set(nation_map.values()):
                raise ValueError('Pais seleccionado sin correspondencia')
            teams=defaultdict(list)
            for c in s.clubs():
                for t in c.teams:
                    if not t.is_affiliate:
                        teams[t.team_id].append(dict(nation=nation_map.get(c.nation_id),gender=c.gender.label.name if c.gender else None,slot=t.slot,name=c.name))
            comps={c.id:dict(database_id=c.database_id,stage_ids=list(c.stage_ids)) for c in s.competitions()}
            fixtures=[dict(comp=f.competition_id,season=f.season_start_year,stage=f.stage_id,
                home=f.home_team_id,away=f.away_team_id,date=f.date.isoformat() if f.date else None,played=f.played) for f in s.fixtures()]
            tables=[dict(comp=t.competition_id,teams=[r.team_id for r in t.rows]) for t in s.league_tables()]
            result=analyze(settings,teams,fixtures,tables,comps,start,end)
            raw_depth = {r['nation_code']:r['raw_values'] for r in settings if r['sex']=='MALE'}
            for row in result['selected_male_settings']:
                row['raw_values']=raw_depth[row['nation_code']]
    if sha_file(path)[0]!=before: raise ValueError('Guardado modificado durante lectura')
    result.update(file=path.name,sha=before,build=SAVE_BUILD,warnings=dict(Counter(w.category.__name__ for w in caught)))
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('save',type=Path);p.add_argument('start',type=dt.date.fromisoformat);p.add_argument('output',type=Path);a=p.parse_args()
    if a.output.exists() or a.output.suffix.lower()!='.json':p.error('Informe JSON nuevo requerido')
    result=capture(a.save,a.start)
    with a.output.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)
    print(result['status'],len(result['groups']))
