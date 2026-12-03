"""Offline annual official-statistics preview for explicitly chosen registered saves.
Registry lineage is declared evidence, not native identity. No writer or reservations.
"""
import argparse
import datetime as dt
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from auditar_calendario_candidato import ro
from fecha_anual import candidate_calendar, as_date, schedule
from estado_ciclo_copia import inspect_candidate_cycle, inspect_cycle
from registro import ancestors, hex_valid, sha_file
from beta_deportiva import build_report
from capturar_beta_deportiva import from_saves

FLAGS = dict(write_authorized=False, permanent_write_authorized=False,
             registration_authorized=False, native_save_identity_verified=False,
             native_lineage_verified=False, applied_ledger_verified=False,
             production_eligible=False, game_writes=0)


def assess_pair(reg, ledger, settings, first_sha, last_sha):
    """Use declared registry chain only; a candidate alone cannot select a parent."""
    def result(status, **extra):
        return dict(status=status, scope='offline_registered_sports_preview_only', **FLAGS, **extra)
    try:
        hex_valid(first_sha); hex_valid(last_sha)
        chain = ancestors(reg, last_sha)
        last = chain[0]
        if first_sha == last_sha or not any(x['sha'] == first_sha for x in chain[1:]):
            return result('BLOCKED_BASELINE_NOT_REGISTERED_ANCESTOR')
        first = next(x for x in chain if x['sha'] == first_sha)
        calendar = candidate_calendar(reg,last['career'],last_sha,last['date'],settings)
        if calendar['status'] != 'CONDITIONAL_CALENDAR_ONLY':
            return result('BLOCKED_CALENDAR', calendar=calendar)
        history = inspect_candidate_cycle(ledger,reg,calendar)
        context = dict(baseline_sha=first_sha, checkpoint_sha=last_sha,
                       calendar=calendar, experimental_cycle=history,
                       baseline_date=as_date(first['date']).isoformat())
        if not calendar['date_reached_if_same_career']:
            return result('WAITING_ANNUAL_DATE', **context)
        if history['status'] == 'FUTURE_CYCLE_REQUIRES_VERIFIED_LINEAGE':
            # Reuse the existing stricter registered copy-link check. Still read only.
            state = dict(career=last['career'], checkpoint=last_sha)
            c = calendar['calendar_if_same_career']
            gate = inspect_cycle(ledger,reg,state,dict(schedule(last['date'],chain[-1]['date'],c['month'],c['day']),**state))
            context['registered_copy_gate'] = gate
            if gate['status'] != 'COPY_LINEAGE_CANDIDATE':
                return result('BLOCKED_EXPERIMENTAL_HISTORY', **context)
            if history['result_sha'] not in {x['sha'] for x in ancestors(reg,first_sha)}:
                return result('BLOCKED_BASELINE_BEFORE_VERIFIED_COPY', **context)
        elif history['status'] != 'NO_EXPERIMENTAL_HISTORY_FOR_CANDIDATE':
            # Also block absent/unreadable ledger; never assume it is empty.
            return result('BLOCKED_EXPERIMENTAL_HISTORY', **context)
        start,end = as_date(first['date']),as_date(last['date'])
        due = dt.date.fromisoformat(calendar['calendar_if_same_career']['due_date'])
        previous_due = due.replace(year=due.year-1)
        if not (365 <= (end-start).days <= 366 and previous_due <= start < due <= end):
            return result('BLOCKED_ANNUAL_WINDOW', **context)
        return result('REGISTERED_PAIR_PREVIEW_CANDIDATE', **context)
    except (ValueError,TypeError,KeyError,OverflowError,OSError,sqlite3.Error) as exc:
        return result('BLOCKED_REGISTERED_PAIR', error=str(exc)[:300])


def preview_pair(reg, ledger, settings, first, last, refs, automatic=False):
    """Hash actual files, run the established official engine only on a due pair."""
    a,b = sha_file(first)[0],sha_file(last)[0]
    gate = assess_pair(reg,ledger,settings,a,b)
    if gate['status'] != 'REGISTERED_PAIR_PREVIEW_CANDIDATE':
        return gate
    report = from_saves(first,last,refs,build_report,automatic=automatic)
    if sha_file(first)[0]!=a or sha_file(last)[0]!=b:
        raise ValueError('Guardado cambiado durante previsualizacion')
    if assess_pair(reg,ledger,settings,a,b)!=gate:
        raise ValueError('Calendario o registro cambiado durante previsualizacion')
    if report.get('write_authorized') is not False or report.get('game_writes')!=0:
        raise ValueError('Informe deportivo inseguro')
    if report.get('estado')=='PREVISUALIZACION_SUPERVISADA':
        c=gate['calendar']['calendar_if_same_career']
        if (report['origen'],report['final'],report['ventana'])!=(a,b,[gate['baseline_date'],c['game_date']]):
            raise ValueError('Informe de otro par')
        status='ANNUAL_OFFICIAL_PREVIEW_ONLY'
    else:
        status='WAITING_DIVISION_SCOPE'
    return dict(gate,status=status,sports_preview=report)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('registry','copy-ledger','settings','baseline','checkpoint','output'):
        p.add_argument('--'+arg,type=Path,required=True)
    scope=p.add_mutually_exclusive_group()
    scope.add_argument('--divisiones',nargs='+',type=int)
    scope.add_argument('--automaticas',action='store_true')
    a=p.parse_args()
    if a.output.exists() or a.output.suffix.lower()!='.json':p.error('Informe JSON nuevo requerido')
    if any(x.suffix.lower()!='.fm' for x in (a.baseline,a.checkpoint)):p.error('Se requieren archivos .fm')
    with closing(ro(a.registry)) as reg:
        result=preview_pair(reg,a.copy_ledger,a.settings,a.baseline,a.checkpoint,a.divisiones,a.automaticas)
    with a.output.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)
    print(json.dumps({k:v for k,v in result.items() if k!='sports_preview'},ensure_ascii=False,indent=2))
    if 'sports_preview' in result:
        print(json.dumps({k:v for k,v in result['sports_preview'].items() if k in ('estado','clubes','vinculados','evaluados','reparto','automatic_scope')},ensure_ascii=False,indent=2))
    print('Informe:',a.output)

if __name__=='__main__':main()
