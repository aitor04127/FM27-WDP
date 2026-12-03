"""Lectura supervisada de dos copias anuales. Las referencias son locales a la carrera."""
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent/'codigo/motor_y_escritores'))
from diagnosticar_periodos import capture as calendar_for
from diagnosticar_ventana_liga import plan_calendar, first_season_window
from division_fases import regular_stage, regular_clubs, stage_candidates


def choose_clubs(calendar, fixtures, refs):
    if not refs or len(refs) != len(set(refs)):
        raise ValueError('Indica referencias de división distintas.')
    plans = {ref:plan_calendar(calendar,ref)['seasons'] for ref in refs}
    groups = defaultdict(set)
    staged = defaultdict(list)
    cores = {}
    for g in calendar['groups']:
        if g['season'] not in plans.get(g['competition'], ()) or g['stage_count'] <= 1:
            continue
        core = regular_stage(g)
        if core is None:
            raise ValueError('AMBIGUOUS_REGULAR_STAGE')
        cores[g['competition'],g['season']] = (g,core)
    for f in fixtures:
        if f.season_start_year not in plans.get(f.competition_id, ()):
            continue
        if (f.home_team_slot != 0 or f.away_team_slot != 0 or
                not f.home_club_uid or not f.away_club_uid):
            raise ValueError('Club o equipo principal ambiguo.')
        key = (f.competition_id,f.season_start_year)
        if key in cores:
            staged[key].append(f)
        else:
            groups[key].update((f.home_club_uid,f.away_club_uid))
    for key,(group,core) in cores.items():
        groups[key] = regular_clubs(group,staged[key],core)
    selection = []
    for ref, seasons in plans.items():
        club_sets = [groups[ref,y] for y in seasons]
        stable = set.intersection(*club_sets)
        if not stable:
            raise ValueError(f'No hay clubes comunes en la referencia {ref}.')
        selection.extend((club,ref) for club in stable)
    if len({c for c,r in selection}) != len(selection):
        raise ValueError('Un club aparece en dos divisiones indicadas.')
    return sorted(selection)


def automatic_references(calendar):
    """Conservative shortlist: selected countries, annual shape, exact latest table.
    No division depth or playable-mode claim. Split/extra-stage cases stay supervised.
    """
    accepted, held = [], {}
    nations = {r['nation_code'] for r in calendar['selected_male_settings']}
    for ref in sorted({g['competition'] for g in calendar['groups']}):
        try:
            plan = plan_calendar(calendar,ref)
            groups = sorted((g for g in calendar['groups'] if g['competition']==ref
                             and g['season'] in plan['seasons']),key=lambda g:g['season'])
            if groups[-1]['nation_code'] not in nations or type(groups[-1]['database_id_candidate']) is not int or groups[-1]['database_id_candidate']<=0:
                raise ValueError('UNCONFIGURED_NATION_OR_INVALID_DATABASE_ID')
            if not all(g['double_round_robin_shape'] and g['stage_count']==1 for g in groups):
                raise ValueError('NON_SIMPLE_ROUND_ROBIN')
            if groups[-1]['exact_table_memberships']!=1:
                raise ValueError('NO_UNIQUE_LATEST_TABLE')
            accepted.append(ref)
        except ValueError as exc:
            held[ref]=str(exc)
    return accepted,held


def scope_coverage(calendar, references, held):
    """Necessary scope coverage, never proof of selected tier or playable mode."""
    settings = calendar['selected_male_settings']
    # Reuse the previously validated candidate interpretation of the raw depth.
    from perfil_alcance_anual import depth_coverage
    configured = {r['nation_code']: r for r in settings}
    if len(configured) != len(settings):
        raise ValueError('Configuracion de pais duplicada')
    divisions = []
    by_nation = defaultdict(list)
    for ref in references:
        plan = plan_calendar(calendar, ref)
        rows = [g for g in calendar['groups'] if g['competition'] == ref and g['season'] in plan['seasons']]
        nation, db = rows[-1]['nation_code'], rows[-1]['database_id_candidate']
        if nation not in configured or type(db) is not int or db <= 0:
            raise ValueError('Referencia fuera de configuracion o sin ID candidato')
        divisions.append(dict(nation_code=nation,database_id=db))
        by_nation[nation].append(ref)
    rows = depth_coverage(settings, divisions)
    for row in rows:
        nation = row['nation_code']
        row.update(division_label=configured[nation]['division_label'],
                   references=sorted(by_nation[nation]), playable_mode='UNKNOWN')
    # Describe the complex formats without pretending their extra stages are league matches.
    split = [dict(reference=g['competition'],season=g['season'],nation_code=g['nation_code'],
                  main_fixtures=g['split_shape']['main_fixtures'],split_fixtures=g['split_shape']['split_fixtures'],
                  other_fixtures=g['split_shape']['other_fixtures'])
             for g in calendar['groups'] if g['competition'] in held and g['played_strictly_inside']
             and g.get('split_shape',{}).get('status')=='SPLIT_SHAPE_CANDIDATE']
    return dict(status='STRUCTURAL_SCOPE_PARTIAL' if not rows or any(not r['distinct_competitions'] or r['missing_minimum'] for r in rows)
                else 'STRUCTURAL_SCOPE_NOT_VERIFIED',countries=rows,
                configured_countries=len(rows),countries_with_candidates=sum(bool(r['references']) for r in rows),
                missing_country_candidates=[r['nation_code'] for r in rows if not r['references']],
                split_formats_held=split,regular_stage_candidates_held=stage_candidates(calendar,held),
                division_scope_verified=False,write_authorized=False)


def automatic_selection(calendar, fixtures):
    refs, held = automatic_references(calendar)
    candidates = {}
    memberships = {}
    # Index once; avoid scanning the full worldwide calendar per division.
    by_ref=defaultdict(list)
    wanted=set(refs)
    for f in fixtures:
        if f.competition_id in wanted:by_ref[f.competition_id].append(f)
    for ref in refs:
        try:
            seasons=plan_calendar(calendar,ref)['seasons']
            all_clubs=set()
            for g in calendar['groups']:
                if g['competition']!=ref or g['season'] not in seasons:continue
                clubs=defaultdict(set)
                pairs=Counter()
                for f in by_ref[ref]:
                    if (f.competition_id,f.season_start_year)!=(ref,g['season']):continue
                    clubs[f.home_club_uid].add(f.home_team_id)
                    clubs[f.away_club_uid].add(f.away_team_id)
                    pairs[f.home_team_id,f.away_team_id]+=1
                if (len(clubs)!=g['teams'] or any(not c or len(ts)!=1 for c,ts in clubs.items())
                        or len(set().union(*clubs.values()))!=len(clubs)):
                    raise ValueError('FIXTURE_CLUB_COUNT_OR_IDENTITY_MISMATCH')
                teams=set().union(*clubs.values())
                expected={(a,b) for a in teams for b in teams if a!=b}
                if set(pairs)!=expected or set(pairs.values())!={1} or sum(pairs.values())!=g['fixtures']:
                    raise ValueError('FIXTURE_ROUND_ROBIN_INCOMPLETE_OR_DUPLICATED')
                all_clubs.update((club,g['season']) for club in clubs)
            candidates[ref]=choose_clubs(calendar,by_ref[ref],[ref])
            memberships[ref]=all_clubs
        except ValueError as exc:
            held[ref]=str(exc)
    owners=defaultdict(set)
    for ref, clubs in memberships.items():
        for club_season in clubs:owners[club_season].add(ref)
    stable_owners=defaultdict(set)
    for ref, rows in candidates.items():
        for club,_ in rows:stable_owners[club].add(ref)
    conflicts=set().union(*(v for v in (*owners.values(),*stable_owners.values()) if len(v)>1))
    for ref in conflicts:
        held[ref]='CLUB_IN_MULTIPLE_CANDIDATE_DIVISIONS'
    # A database ID may map to multiple local references. Do not select either by guess.
    by_db=defaultdict(set)
    for ref in candidates:
        plan=plan_calendar(calendar,ref)
        group=next(g for g in calendar['groups'] if g['competition']==ref and g['season']==plan['seasons'][-1])
        by_db[group['database_id_candidate']].add(ref)
    for refs in by_db.values():
        if len(refs)>1:
            for ref in refs:held.setdefault(ref,'AMBIGUOUS_DATABASE_COMPETITION_REFERENCE')
            conflicts.update(refs)
    selection=sorted(row for ref,rows in candidates.items() if ref not in conflicts for row in rows)
    scope=dict(status='AUTOMATIC_STRUCTURAL_SCOPE_CANDIDATE_ONLY',
               references=sorted(set(r for c,r in selection)),held=held,
               division_depth_verified=False,playable_mode_verified=False,
               write_authorized=False)
    scope['coverage']=scope_coverage(calendar,scope['references'],held)
    return selection,scope


def confirmed_profile_refs(calendar, profile, career):
    """Resolve an existing explicit profile to this save's local references.
    No inferred division level; every confirmed division must resolve uniquely.
    """
    from perfil_alcance_anual import POLICY, valid_career, require_depth
    valid_career(career)
    settings=sorted([{k:r[k] for k in ('nation_code','division_label','raw_values')}
                     for r in calendar['selected_male_settings']],key=lambda r:r['nation_code'])
    if (profile.get('schema')!=1 or profile.get('policy')!=POLICY or
            profile.get('career')!=career or profile.get('write_authorized') is not False or
            profile.get('settings')!=settings):
        raise ValueError('Perfil confirmado ajeno o configuracion cambiada')
    divisions=profile['divisions']; ids=[d['database_id'] for d in divisions]
    if not ids or len(ids)!=len(set(ids)) or {d['nation_code'] for d in divisions}!={r['nation_code'] for r in settings}:
        raise ValueError('Perfil confirmado incompleto o ambiguo')
    require_depth(settings,divisions)
    result={}
    for d in divisions:
        refs={g['competition'] for g in calendar['groups'] if g['database_id_candidate']==d['database_id']}
        eligible=[]
        for ref in refs:
            try:
                plan=plan_calendar(calendar,ref)
                active=[g for g in calendar['groups'] if g['competition']==ref and g['season'] in plan['seasons']]
                if active and all(g['database_id_candidate']==d['database_id'] and g['nation_code']==d['nation_code']
                        and g['teams']==d['expected_teams'] and g['stage_count']==1 and g['double_round_robin_shape']
                        and g['exact_table_memberships']==1 for g in active):eligible.append(ref)
            except ValueError:continue
        if len(eligible)!=1 or eligible[0] in result:
            raise ValueError('Division confirmada no resuelta sin ambiguedad: '+str(d['database_id']))
        result[eligible[0]]=d['expected_teams']
    return result


def from_saves(first, last, refs, build_report, *, automatic=False, initial_window=None, confirmed_profile=None, career=None):
    import fmsave
    from evidencia.motor_oficial_20261202.leer_divisiones import read, sha
    from participacion_fechada import capture
    if first.samefile(last):
        raise ValueError('Selecciona dos copias de fechas distintas.')
    baseline = sha(first)
    with fmsave.open(first,strict=True) as save:
        if save.info.game!='FM27' or save.info.build!='27.1.1+2511875':
            raise ValueError('Versión del guardado inicial incompatible.')
        start = save.info.game_date
    if not isinstance(start,date):
        raise ValueError('Falta fecha de inicio.')
    calendar = calendar_for(last,start)
    if initial_window is not None:
        calendar['first_season_window']=initial_window
    if not first_season_window(calendar) and not 365 <= (date.fromisoformat(calendar["end"])-start).days <= 366:
        raise ValueError("Se necesitan dos copias separadas por una temporada anual.")
    profile_refs=None; personal_scope=None
    from alcance_personal import POLICY as PERSONAL_POLICY
    if confirmed_profile is not None and confirmed_profile.get("policy")==PERSONAL_POLICY:
        if refs or automatic:raise ValueError("Elige solo el perfil personal confirmado.")
        from alcance_personal import resolve_saves
        selection,personal_scope=resolve_saves(first,last,calendar,confirmed_profile,career)
        refs=sorted({r for _,r in selection})
    elif confirmed_profile is not None:
        if refs or automatic:raise ValueError("Elige solo el perfil confirmado.")
        profile_refs=confirmed_profile_refs(calendar,confirmed_profile,career)
        refs=sorted(profile_refs)
    if refs and automatic:
        raise ValueError("Elige alcance explicito o automatico.")
    if not refs and not automatic:
        choices = {}
        for ref in sorted({g['competition'] for g in calendar['groups']}):
            try:
                seasons = plan_calendar(calendar,ref)['seasons']
            except ValueError:
                continue
            group = next(g for g in calendar['groups'] if g['competition']==ref and g['season']==seasons[-1])
            choices[ref] = dict(pais=group['nation_code'],ejemplos=group['club_examples'])
        return dict(referencias_candidatas=choices, write_authorized=False, game_writes=0)
    if personal_scope is None:
        with fmsave.open(last,strict=True) as save:
            if automatic:
                selection,scope = automatic_selection(calendar,save.fixtures())
            else:
                selection = choose_clubs(calendar, save.fixtures(),refs)
    if profile_refs is not None and Counter(r for _,r in selection)!=profile_refs:
        raise ValueError("Cobertura de clubes del perfil incompleta")
    if not selection:
        return dict(automatic_scope=scope,write_authorized=False,game_writes=0)
    _, cur_stats, cur = read(last,selection)
    _, old_stats, old = read(first,selection)
    if baseline != old['sha']:
        raise ValueError('La primera copia ha cambiado.')
    report = build_report(old,cur,old_stats,cur_stats,calendar,selection)
    report['participacion_fechada_parcial'] = capture(last,(old,cur),calendar,selection)
    if automatic:report['automatic_scope']=scope
    if profile_refs is not None:
        report['confirmed_profile_scope']=dict(references=sorted(profile_refs),clubs=len(selection),division_scope_verified=False,write_authorized=False)
    if personal_scope is not None:
        report['confirmed_profile_scope']=dict(personal_scope,references=sorted(refs),clubs=len(selection))
    return report
