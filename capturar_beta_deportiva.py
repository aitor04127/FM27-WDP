"""Lectura supervisada de dos copias anuales. Las referencias son locales a la carrera."""
from collections import defaultdict
from datetime import date
from diagnosticar_periodos import capture as calendar_for
from diagnosticar_ventana_liga import plan_calendar


def choose_clubs(calendar, fixtures, refs):
    if not refs or len(refs) != len(set(refs)):
        raise ValueError('Indica referencias de división distintas.')
    plans = {ref:plan_calendar(calendar,ref)['seasons'] for ref in refs}
    groups = defaultdict(set)
    for f in fixtures:
        if f.season_start_year not in plans.get(f.competition_id, ()):
            continue
        if (f.home_team_slot != 0 or f.away_team_slot != 0 or
                not f.home_club_uid or not f.away_club_uid):
            raise ValueError('Club o equipo principal ambiguo.')
        groups[f.competition_id,f.season_start_year].update((f.home_club_uid,f.away_club_uid))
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
    for ref in sorted({g['competition'] for g in calendar['groups']}):
        try:
            plan = plan_calendar(calendar,ref)
            groups = sorted((g for g in calendar['groups'] if g['competition']==ref
                             and g['season'] in plan['seasons']),key=lambda g:g['season'])
            if not all(g['double_round_robin_shape'] and g['stage_count']==1 for g in groups):
                raise ValueError('NON_SIMPLE_ROUND_ROBIN')
            if groups[-1]['exact_table_memberships']!=1:
                raise ValueError('NO_UNIQUE_LATEST_TABLE')
            accepted.append(ref)
        except ValueError as exc:
            held[ref]=str(exc)
    return accepted,held


def automatic_selection(calendar, fixtures):
    refs, held = automatic_references(calendar)
    candidates = {}
    # Index once; avoid scanning the full worldwide calendar per division.
    by_ref=defaultdict(list)
    wanted=set(refs)
    for f in fixtures:
        if f.competition_id in wanted:by_ref[f.competition_id].append(f)
    for ref in refs:
        try:
            seasons=plan_calendar(calendar,ref)['seasons']
            for g in calendar['groups']:
                if g['competition']!=ref or g['season'] not in seasons:continue
                clubs=defaultdict(set)
                for f in by_ref[ref]:
                    if (f.competition_id,f.season_start_year)!=(ref,g['season']):continue
                    clubs[f.home_club_uid].add(f.home_team_id)
                    clubs[f.away_club_uid].add(f.away_team_id)
                if (len(clubs)!=g['teams'] or any(not c or len(ts)!=1 for c,ts in clubs.items())
                        or len(set().union(*clubs.values()))!=len(clubs)):
                    raise ValueError('FIXTURE_CLUB_COUNT_OR_IDENTITY_MISMATCH')
            candidates[ref]=choose_clubs(calendar,by_ref[ref],[ref])
        except ValueError as exc:
            held[ref]=str(exc)
    owners=defaultdict(set)
    for ref, rows in candidates.items():
        for club,_ in rows:owners[club].add(ref)
    conflicts=set().union(*(v for v in owners.values() if len(v)>1))
    for ref in conflicts:
        held[ref]='CLUB_IN_MULTIPLE_CANDIDATE_DIVISIONS'
    selection=sorted(row for ref,rows in candidates.items() if ref not in conflicts for row in rows)
    scope=dict(status='AUTOMATIC_STRUCTURAL_SCOPE_CANDIDATE_ONLY',
               references=sorted(set(r for c,r in selection)),held=held,
               division_depth_verified=False,playable_mode_verified=False,
               write_authorized=False)
    return selection,scope


def from_saves(first, last, refs, build_report, *, automatic=False):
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
    if not 365 <= (date.fromisoformat(calendar["end"])-start).days <= 366:
        raise ValueError("Se necesitan dos copias separadas por una temporada anual.")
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
    with fmsave.open(last,strict=True) as save:
        if automatic:
            selection,scope = automatic_selection(calendar,save.fixtures())
        else:
            selection = choose_clubs(calendar, save.fixtures(),refs)
    if not selection:
        return dict(automatic_scope=scope,write_authorized=False,game_writes=0)
    _, cur_stats, cur = read(last,selection)
    _, old_stats, old = read(first,selection)
    if baseline != old['sha']:
        raise ValueError('La primera copia ha cambiado.')
    report = build_report(old,cur,old_stats,cur_stats,calendar,selection)
    report['participacion_fechada_parcial'] = capture(last,(old,cur),calendar,selection)
    if automatic:report['automatic_scope']=scope
    return report
