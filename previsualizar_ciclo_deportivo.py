"""Offline annual official-statistics preview for registered or corroborated local paths.
Neither path is native identity. The local queue is not an applied ledger. No writer.
"""
import argparse
import datetime as dt
import json
import sqlite3
import uuid
from contextlib import closing
from pathlib import Path

from auditar_calendario_candidato import ro
from fecha_anual import candidate_calendar, as_date, schedule, load_settings
from estado_ciclo_copia import inspect_candidate_cycle, inspect_cycle
from registro import ancestors, hex_valid, sha_file
from beta_deportiva import build_report, candidate_pa_changes
from capturar_beta_deportiva import from_saves
from diagnosticar_ventana_liga import FIRST_SEASON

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



def assess_local_pair(db, graph, settings, first_sha, last_sha):
    """Consume the existing pending queue, without registering or reserving a cycle.

    This is an analysis-only alternative to the registered pair path. Never use
    its output as a native write plan or evidence of an unapplied production year.
    """
    from auditar_componentes_residentes import describe
    def result(status, **extra):
        return dict(status=status, scope='offline_local_sports_preview_only',
                    selected_parent=None, selected_checkpoint=None, ui_authorized=False,
                    **FLAGS, **extra)
    try:
        a,b = hex_valid(first_sha),hex_valid(last_sha)
        if db.execute('PRAGMA user_version').fetchone()[0] != 2:
            return result('WAITING_LOCAL_ANNUAL_MIGRATION')
        paths = [describe(graph,s).get('requested_root_path',{}) for s in (a,b)]
        if any(p.get('status')!='REQUESTED_PATH_LOAD_CORROBORATED_ONLY' for p in paths):
            return result('BLOCKED_LOCAL_PATH')
        left,right = [p['path'] for p in paths]
        if a==b or a not in right[:-1] or left!=right[:right.index(a)+1]:
            return result('BLOCKED_LOCAL_BASELINE_NOT_ANCESTOR')
        root=right[0]
        members=[db.execute('SELECT id FROM local_member WHERE sha=?',(s,)).fetchone() for s in right]
        if any(x is None for x in members) or len({x[0] for x in members})!=1:
            return result('BLOCKED_LOCAL_UUID_MEMBERSHIP')
        ident=members[0][0]
        if str(uuid.UUID(ident))!=ident:
            return result('BLOCKED_LOCAL_UUID_MEMBERSHIP')
        stored=db.execute('SELECT root,first_reference_date FROM local_identity WHERE id=?',(ident,)).fetchone()
        if stored is None or stored[0]!=root:
            return result('BLOCKED_LOCAL_UUID_ROOT')
        dates=[as_date(graph['node_metadata'][s][1]) for s in right]
        if dates!=sorted(dates):
            return result('BLOCKED_LOCAL_PATH_CHRONOLOGY')
        start,end=as_date(graph['node_metadata'][a][1]),dates[-1]
        reference=as_date(stored[1])
        if start<reference or end<reference:
            return result('BLOCKED_LOCAL_BEFORE_REFERENCE')
        month,day=load_settings(settings)
        calendar=schedule(graph['node_metadata'][b][1],stored[1],month,day)
        ctx=dict(local_observed_uuid=ident,baseline_sha=a,checkpoint_sha=b,
                 baseline_date=start.isoformat(),checkpoint_date=end.isoformat(),
                 observed_path=right,cycle_year=calendar['cycle_year'],due_date=calendar['due_date'],
                 next_due_date=calendar['next_due_date'])
        if calendar['status']!='DATE_REACHED_READ_ONLY':
            return result('WAITING_ANNUAL_DATE',**ctx)
        row=db.execute('SELECT cycle_year,sha,observed_date,due_date FROM local_annual_candidate WHERE id=? ORDER BY cycle_year DESC LIMIT 1',(ident,)).fetchone()
        if row is None:
            return result('WAITING_LOCAL_ANNUAL_CANDIDATE',**ctx)
        expected=(calendar['cycle_year'],b,graph['node_metadata'][b][1],calendar['due_date'])
        if tuple(row)!=expected:
            return result('BLOCKED_LOCAL_ANNUAL_CANDIDATE_MISMATCH',**ctx)
        due=dt.date.fromisoformat(calendar['due_date'])
        previous=due.replace(year=due.year-1)
        days=(end-start).days
        if not (previous <= start < due <= end):
            return result('BLOCKED_ANNUAL_WINDOW',window_days=days,**ctx)
        if not 365 <= days <= 366:
            # Only the very first observed cycle, starting at its actual reference.
            # Later seasons keep their original annual contract. Short windows only
            # admit complete season buckets and zero official activity at baseline.
            if not (0<days<365 and start==reference and previous<=reference<due and end.year==due.year):
                return result('BLOCKED_ANNUAL_WINDOW',window_days=days,**ctx)
            ctx.update(initial_window=dict(policy=FIRST_SEASON,reference_date=start.isoformat(),due_date=due.isoformat()),window_days=days)
        return result('LOCAL_ANNUAL_SPORTS_PREVIEW_CANDIDATE',**ctx)
    except (ValueError,TypeError,KeyError,IndexError,OverflowError,OSError,sqlite3.Error) as exc:
        return result('BLOCKED_LOCAL_SPORTS_PAIR',error=str(exc)[:300])



def choose_local_baseline(db, graph, settings, last, last_sha):
    """Find a unique available annual ancestor from observed path aliases.

    Search only the supplied checkpoint's directory and only previously observed
    paths, not all saves. A name match never replaces a hash check. Multiple
    eligible contents need an explicit baseline; aliases of one SHA are fine.
    """
    from auditar_componentes_residentes import describe
    base=dict(scope='offline_local_sports_preview_only',selected_parent=None,
              selected_checkpoint=None,ui_authorized=False,**FLAGS)
    path=describe(graph,last_sha).get('requested_root_path',{})
    if path.get('status')!='REQUESTED_PATH_LOAD_CORROBORATED_ONLY':
        return None,dict(base,status='BLOCKED_LOCAL_PATH')
    candidates=[];statuses={}
    for sha in path['path'][:-1]:
        gate=assess_local_pair(db,graph,settings,sha,last_sha)
        statuses[sha]=gate['status']
        if gate['status']=='LOCAL_ANNUAL_SPORTS_PREVIEW_CANDIDATE':
            candidates.append(sha)
    if not candidates:
        return None,dict(base,status='WAITING_LOCAL_ELIGIBLE_BASELINE',ancestor_statuses=statuses)
    parent=last.resolve().parent
    found={}
    # Existing registry path index, not an unrestricted filesystem search.
    for item in graph.get('path_index',{}).values():
        for version in item['versions']:
            sha=version['sha']
            if sha not in candidates or sha in found:continue
            p=Path(version['path'])
            if not p.is_absolute() or p.suffix.lower()!='.fm' or p.is_symlink():continue
            try:
                if p.resolve().parent==parent and p.is_file() and sha_file(p)[0]==sha:
                    found[sha]=p
            except (OSError,ValueError):continue
    if len(found)!=1:
        return None,dict(base,status='AMBIGUOUS_LOCAL_BASELINE' if found else 'WAITING_LOCAL_BASELINE_FILE',
                         eligible_baseline_shas=candidates,available_baseline_shas=sorted(found))
    return next(iter(found.values())),None


def build_local_report(old,cur,before,after,calendar,selection):
    report=build_report(old,cur,before,after,calendar,selection)
    changes=candidate_pa_changes(report,cur)
    report['pa_targets_candidate']=dict(scope='offline_pa_targets_only',targets=changes,
        count=len(changes),write_authorized=False,game_writes=0,production_eligible=False)
    return report


def preview_local_pair(snapshot, first, last, refs=None, automatic=True):
    """snapshot(a,b) re-reads both stores; no mutable transaction during extraction."""
    a,b=sha_file(first)[0],sha_file(last)[0]
    gate=snapshot(a,b)
    if gate['status']!='LOCAL_ANNUAL_SPORTS_PREVIEW_CANDIDATE':
        return gate
    options={'initial_window':gate['initial_window']} if 'initial_window' in gate else {}
    report=from_saves(first,last,refs,build_local_report,automatic=automatic,**options)
    if sha_file(first)[0]!=a or sha_file(last)[0]!=b:
        raise ValueError('Guardado cambiado durante previsualizacion')
    if snapshot(a,b)!=gate:
        raise ValueError('Registro local cambiado durante previsualizacion')
    if report.get('write_authorized') is not False or type(report.get('game_writes')) is not int or report['game_writes']!=0:
        raise ValueError('Informe deportivo inseguro')
    if report.get('estado')=='PREVISUALIZACION_SUPERVISADA':
        if (report['origen'],report['final'],report['ventana'])!=(a,b,[gate['baseline_date'],gate['checkpoint_date']]):
            raise ValueError('Informe de otro par')
        if 'initial_window' in gate and report.get('initial_window')!=gate['initial_window']:
            raise ValueError('Informe sin contrato de primera temporada')
        status='LOCAL_ANNUAL_OFFICIAL_PREVIEW_ONLY'
    else:
        status='WAITING_DIVISION_SCOPE'
    return dict(gate,status=status,sports_preview=report)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('settings','checkpoint','output'):
        p.add_argument('--'+arg,type=Path,required=True)
    for arg in ('baseline','registry','copy-ledger','local-store','observations','folder'):
        p.add_argument('--'+arg,type=Path)
    scope=p.add_mutually_exclusive_group()
    scope.add_argument('--divisiones',nargs='+',type=int)
    scope.add_argument('--automaticas',action='store_true')
    a=p.parse_args()
    if a.output.exists() or a.output.suffix.lower()!='.json':p.error('Informe JSON nuevo requerido')
    if any(x.suffix.lower()!='.fm' for x in (a.baseline,a.checkpoint) if x is not None):p.error('Se requieren archivos .fm')
    if a.local_store is not None:
        if a.registry or a.copy_ledger or not a.observations or not a.folder:
            p.error('Modo local: indica --local-store, --observations y --folder, sin --registry ni --copy-ledger')
        from auditar_identidad_local import NAME
        from auditar_ascendencia_observada import audit
        if a.local_store.name!=NAME or a.local_store.is_symlink():
            p.error('Registro local incompatible')
        def snapshot(first,last):
            graph=audit(a.folder,[],a.observations,persistent_only=True)['graph']
            with closing(ro(a.local_store)) as db:
                db.execute('BEGIN')
                return assess_local_pair(db,graph,a.settings,first,last)
        baseline=a.baseline
        result=None
        if baseline is None:
            graph=audit(a.folder,[],a.observations,persistent_only=True)['graph']
            with closing(ro(a.local_store)) as db:
                db.execute('BEGIN')
                baseline,result=choose_local_baseline(db,graph,a.settings,a.checkpoint,sha_file(a.checkpoint)[0])
        if baseline is not None:
            result=preview_local_pair(snapshot,baseline,a.checkpoint,a.divisiones,automatic=not bool(a.divisiones))
    else:
        if not a.registry or not a.copy_ledger or not a.baseline or a.observations or a.folder:
            p.error('Modo registrado: indica --registry, --copy-ledger y --baseline')
        with closing(ro(a.registry)) as reg:
            result=preview_pair(reg,a.copy_ledger,a.settings,a.baseline,a.checkpoint,a.divisiones,a.automaticas)
    with a.output.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)
    print(json.dumps({k:v for k,v in result.items() if k!='sports_preview'},ensure_ascii=False,indent=2))
    if 'sports_preview' in result:
        print(json.dumps({k:v for k,v in result['sports_preview'].items() if k in ('estado','clubes','vinculados','evaluados','reparto','automatic_scope')},ensure_ascii=False,indent=2))
    print('Informe:',a.output)

if __name__=='__main__':main()
