"""Previsualización anual de PA sobre capturas offline de WDP."""
import argparse
from collections import Counter
import json
from pathlib import Path
import tempfile
import sys

from previsualizar_rendimiento_oficial import bind, preview, report, verify_motor
from continuidad_oficial import preview_participation
from participacion_fechada import capture

ROOT = Path(__file__).resolve().parent
SAMPLE = ROOT / 'evidencia/motor_oficial_20261202/divisiones'
CALENDAR = ROOT / 'evidencia/fases_periodos_20261202/Girona_2028.json'


def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def evaluate(folder, calendar_path, save=None):
    old, cur, before, after, selection = (load(folder / (n + '.json')) for n in
        ('old_players','current_players','old_stats','current_stats','selection'))
    calendar = load(calendar_path)
    output = build_report(old,cur,before,after,calendar,selection)
    if save:
        output['participacion_fechada_parcial'] = capture(save,(old,cur),calendar,selection)
    return output


def build_report(old,cur,before,after,calendar,selection):
    verify_motor()
    stats = report(before, after, calendar, selection)
    rows, identity = bind(stats, old, cur, before, after)
    result = preview(rows, detail=True)
    proposed = {r['uid']:r for r in result['rows']}
    listing = []
    for r in rows:
        decision = proposed.get(r['uid'])
        try:
            continuity = preview_participation(r)['status']
        except (ValueError, KeyError, TypeError):
            continuity = 'INVALID_ROW'
        listing.append(dict(uid=r['uid'], nombre=r['name'], club=r['club_uid'],
            minutos=r['combined']['minutes'], ca=r['ca'], pa_actual=r['pa'],
            pa_propuesta=decision['new_pa'] if decision else None,
            motivo_retencion=result['held_by_uid'].get(r['uid']), continuidad=continuity))
    held_stats = Counter()
    for club in stats['clubs']:
        held_stats.update(club['held'])
    output = dict(estado='PREVISUALIZACION_SUPERVISADA', seleccion=selection,
        cobertura_anual_verificada=False, identidad_carrera_verificada=False,
        avisos_lector={'inicio':old.get('warnings',{}),'final':cur.get('warnings',{})},
        ventana=stats['window'], origen=stats['baseline'], final=stats['checkpoint'],
        clubes=len(stats['clubs']), claves_club_examinadas=sum(c['examined'] for c in stats['clubs']),
        retenidos_estadisticas=dict(held_stats), retenidos_identidad=identity,
        vinculados=len(rows), evaluados=result['evaluated'], retenidos_motor=result['held'],
        reparto=result['summary']['delta_pa']['distribution'], jugadores=listing,
        write_authorized=False, game_writes=0)
    if 'first_season_window' in calendar:
        output['initial_window']=calendar['first_season_window']
    return output


def candidate_pa_changes(report, current):
    """Shared conversion of sports proposals; not a native plan or authorization."""
    from datetime import date
    if (report.get('estado')!='PREVISUALIZACION_SUPERVISADA' or
            report.get('write_authorized') is not False or report.get('game_writes')!=0 or
            report.get('final')!=current['sha'] or report['ventana'][1]!=current['game_date']):
        raise ValueError('Informe deportivo incompatible')
    players={}
    for p in current['players']:
        players.setdefault(p['uid'],[]).append(p)
    changes=[]; seen=set()
    for row in report['jugadores']:
        pa, proposed = row['pa_actual'], row['pa_propuesta']
        if proposed is None or proposed == pa:
            continue
        uid,ca=row['uid'],row['ca']
        if (type(uid) is not int or uid<=0 or uid in seen or
                any(type(v) is not int for v in (ca,pa,proposed)) or not 1<=ca<=pa<proposed<=200):
            raise ValueError('Propuesta PA invalida o duplicada')
        matches=players.get(uid,[])
        if len(matches)!=1 or (matches[0]['ca'],matches[0]['pa'])!=(ca,pa):
            raise ValueError('Jugador ambiguo o PA/CA de origen distinto')
        birth=date.fromisoformat(matches[0]['birth'])
        changes.append(dict(uid=uid,birth=birth.year*10000+birth.month*100+birth.day,
                            ca=ca,pa=pa,new_ca=ca,new_pa=proposed))
        seen.add(uid)
    return changes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capturas', type=Path, help='Carpeta con las cinco capturas de WDP')
    parser.add_argument('--calendario', type=Path)
    parser.add_argument('--guardado-final', type=Path, help='Copia opcional para contrastar partidos fechados')
    parser.add_argument('--salida', type=Path, help='Informe JSON nuevo')
    parser.add_argument('--copias', nargs=2, type=Path, metavar=('INICIAL','FINAL'))
    parser.add_argument('--divisiones', nargs='+', type=int, help='Referencias confirmadas para esta carrera')
    args = parser.parse_args()
    if args.copias and (args.capturas or args.calendario or args.guardado_final):
        parser.error('Elige copias FM o capturas JSON.')
    if args.divisiones and not args.copias:
        parser.error('--divisiones requiere --copias.')
    if bool(args.capturas) != bool(args.calendario):
        parser.error('Indica juntos --capturas y --calendario.')
    if args.salida and (args.salida.suffix.lower() != '.json' or args.salida.exists()):
        parser.error('Elige un archivo de salida JSON nuevo.')
    errors = (OSError,ValueError,KeyError,ImportError)
    if args.copias or args.guardado_final:
        sys.path.insert(0,str(ROOT / 'dependencias/fmsave_01410'))
    try:
        if args.copias or args.guardado_final:
            from fmsave._errors import FmsaveError
            errors += (FmsaveError,)
        if args.copias:
            from capturar_beta_deportiva import from_saves
            result = from_saves(*args.copias,args.divisiones,build_report)
        else:
            result = evaluate(args.capturas or SAMPLE, args.calendario or CALENDAR, args.guardado_final)
        data = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)
        if args.salida:
            path=args.salida
        else:
            path=Path(tempfile.mkdtemp(prefix='WDP_deportiva_'))/'informe.json'
        with path.open('x',encoding='utf-8') as stream:
            stream.write(data)
    except errors as exc:
        parser.exit(1,f'No se pudo completar la previsualización: {exc}\n')
    if 'referencias_candidatas' in result:
        print(f"Consulta las referencias y clubes en {path.resolve()}")
        return
    print(f"{result['clubes']} clubes · {result['vinculados']} jugadores vinculados · {result['evaluados']} evaluados")
    counts = result['reparto']
    print(f"PA propuesta: {counts['up']} subidas, {counts['same']} sin cambio, {counts['down']} bajadas.")
    for row in sorted((p for p in result['jugadores'] if p['pa_propuesta'] is not None
                       and p['pa_propuesta'] != p['pa_actual']),
                      key=lambda p:(p['pa_actual']-p['pa_propuesta'],p['nombre']))[:5]:
        print(f"  {row['nombre']} · PA {row['pa_actual']} a {row['pa_propuesta']} · {row['minutos']} minutos")
    print(f"Informe: {path.resolve()}")


if __name__=='__main__':
    main()
