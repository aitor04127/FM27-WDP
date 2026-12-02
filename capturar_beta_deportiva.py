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


def from_saves(first, last, refs, build_report):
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
    if not refs:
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
        selection = choose_clubs(calendar, save.fixtures(),refs)
    _, cur_stats, cur = read(last,selection)
    _, old_stats, old = read(first,selection)
    if baseline != old['sha']:
        raise ValueError('La primera copia ha cambiado.')
    report = build_report(old,cur,old_stats,cur_stats,calendar,selection)
    report['participacion_fechada_parcial'] = capture(last,(old,cur),calendar,selection)
    return report
