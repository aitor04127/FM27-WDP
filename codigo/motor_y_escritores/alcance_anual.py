"""Conservative selected-division membership for annual preview, including open leagues.
No claim of native identity or rolling 12-month statistics: active rows are aggregates.
"""
from collections import Counter, defaultdict
import datetime as dt
from pathlib import Path
import sys


def selected_settings(path):
    # Reuse the one existing summary parser. Repository and installed layouts differ.
    root = Path(__file__).resolve().parent
    for candidate in (root.parent / 'menu_0982', root.parent / 'menu', root.parent):
        if (candidate / 'alcance_resumen.py').is_file():
            sys.path.append(str(candidate)); break
    from alcance_resumen import read_summary
    from alcance_seleccionado import selected_male_settings
    rows=read_summary(path)
    selected_male_settings(rows)  # validate all country/sex entries
    return sorted([dict(nation_code=r['nation_code'],division_label=r['division_label'],raw_values=r['raw_values']) for r in rows if r['sex']=='MALE'],key=lambda r:r['nation_code'])

def selected_nations(path):
    return {r['nation_code'] for r in selected_settings(path)}


def previous_year(end):
    try:
        return end.replace(year=end.year-1)
    except ValueError:  # Feb 29
        return end.replace(year=end.year-1, day=28)


def resolve_annual(cur, inventory, selection, start, end, nations):
    """Explicit selection plus reader-derived male/nation and schedule/table checks.
    Scheduled (not necessarily played) round robin is a conservative membership test.
    No playoffs or completion requirement. Ambiguity is held, never inferred as safe.
    """
    if any(not isinstance(key,str) or len(key.split(':'))!=2 for key in selection):
        raise ValueError('Clave de division invalida')
    comps=[int(key.split(':')[0]) for key in selection]
    if len(comps)!=len(set(comps)):
        raise ValueError('Varias temporadas de la misma competicion')
    groups = defaultdict(list)
    for f in cur['fixtures']:
        groups[f.get('comp'), f.get('season')].append(f)
    lookup = {r['key']:r for r in inventory}
    members = defaultdict(set); diagnostics = {}
    lower = max(start, previous_year(end))
    for key, (label, n) in selection.items():
        c,y = map(int,key.split(':')); row=lookup.get(key); fs=groups[c,y]
        d=dict(label=label,season_start=y,expected_teams=n,regular_teams=0,
               status='catalog_missing',season_closure_verified=False,
               division_scope_verified=False,rolling_period_verified=False,
               sample_policy='ACTIVE_SEASON_AGGREGATE_ONLY',played_by_team={})
        diagnostics[c]=d
        if not row or not fs: continue
        if any(not f.get('date') for f in fs):
            d['status']='undated_fixture'; continue
        if any(type(f.get('home')) is not int or type(f.get('away')) is not int or f['home']<0 or f['away']<0 or f['home']==f['away'] or type(f.get('played')) is not bool for f in fs):
            d['status']='invalid_fixture_identity_or_status'; continue
        events={(f['home'],f['away'],f['date']) for f in fs}
        if len(events)!=len(fs):
            d['status']='duplicate_fixture_event'; continue
        pairs=Counter((f['home'],f['away']) for f in fs)
        all_teams={t for p in pairs for t in p}
        # Avoid mixing split/knockout phases or other groups into a candidate.
        if len(all_teams)!=n or any((a,b) not in pairs for a in all_teams for b in all_teams if a!=b):
            d['status']='schedule_membership_ambiguous'; continue
        maps={t['team']:t['clubs'] for t in row['teams']}
        if any(len(maps.get(t,[]))!=1 for t in all_teams):
            d['status']='club_mapping_ambiguous'; continue
        clubs=[maps[t][0] for t in all_teams]
        countries={x.get('nation_code') for x in clubs}
        if any(x.get('gender')!='MEN' or x.get('slot')!=0 for x in clubs) or len(countries)!=1 or not countries<=nations:
            d['status']='male_selected_nation_unproven'; continue
        # All full-size candidate tables must agree, not just one convenient table.
        tables=[tb['teams'] for tb in row['table_candidates'] if tb['team_count']==n]
        if not tables or any(len(ts)!=n or {t['team'] for t in ts}!=all_teams for ts in tables):
            d['status']='table_membership_unproven'; continue
        dates=[dt.date.fromisoformat(f['date']) for f in fs]
        played=Counter()
        if min(dates)<lower or min(dates)>end:
            d['status']='active_season_outside_observed_window'; continue
        if any(f['played'] is True and day>end for f,day in zip(fs,dates)):
            d['status']='future_fixture_marked_played'; continue
        for f,day in zip(fs,dates):
            if f['played'] is True and lower<=day<=end:
                played.update((f['home'],f['away']))
        if any(type(t.get('played')) is not int or t['played']!=played.get(t['team'],0) for table in tables for t in table):
            d['status']='table_played_count_mismatch'; continue
        if not played:
            d['status']='no_observed_matches'; continue
        d.update(status='annual_membership_candidate',regular_teams=n,
                 nation_code=next(iter(countries)),played_by_team=dict(played),
                 table_played_counts_match=True,
                 observed_start=min(dates).isoformat(),observed_end=end.isoformat(),
                 scheduled_end=max(dates).isoformat(),
                 open_schedule=any(f['played'] is not True for f in fs))
        for t in all_teams:members[t].add(c)
    conflicts={c for opts in members.values() if len(opts)>1 for c in opts}
    if conflicts:
        for c in conflicts:diagnostics[c].update(regular_teams=0,status='overlapping_selected_competitions')
        members={t:opts-conflicts for t,opts in members.items() if opts-conflicts}
    return members,diagnostics
