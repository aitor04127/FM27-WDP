"""Conecta el cálculo deportivo con el ensayo anual en memoria."""
from beta_deportiva import build_report
from transaccion_anual import MemoryBackend, rehearse


def beta_changes(schedule, state, old, current, before, after, calendar, selection):
    """One sports-to-target conversion for simulation and native preflight."""
    report = build_report(old, current, before, after, calendar, selection)
    if report['final'] != state['checkpoint']:
        raise ValueError('La evaluación corresponde a otro guardado')
    if int(report['ventana'][1].replace('-', '')) != state['date']:
        raise ValueError('La evaluación corresponde a otra fecha')
    if int(report['ventana'][1][:4]) != schedule['cycle_year']:
        raise ValueError('La evaluación corresponde a otro ciclo anual')

    births = {}
    for player in current['players']:
        births.setdefault(player['uid'], set()).add(player['birth'])
    changes = []
    for row in report['jugadores']:
        pa, proposed = row['pa_actual'], row['pa_propuesta']
        if proposed is None or proposed == pa:
            continue
        if proposed < pa:
            raise ValueError('La beta supervisada solo ensaya subidas de PA')
        uid, ca = row['uid'], row['ca']
        if len(births[uid]) != 1:
            raise ValueError('Nacimiento ambiguo en el guardado evaluado')
        birth, = births[uid]
        changes.append(dict(uid=uid, birth=int(birth.replace('-', '')),
                            ca=ca, pa=pa, new_ca=ca, new_pa=proposed))
    return report, changes


def rehearse_beta(ledger, schedule, state, snapshot, old, current, before, after,
                  calendar, selection):
    _, changes = beta_changes(schedule, state, old, current, before, after, calendar, selection)
    if not changes:
        return dict(status='NO_PA_CHANGES', write_authorized=False, game_writes=0)
    return rehearse(ledger, schedule, state, snapshot, changes, MemoryBackend(snapshot))
