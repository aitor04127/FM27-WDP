"""Live general career diagnosis, read-only. Never run the writer or register.
Outputs a new optional JSON report; requires a valid Windows WDP session.
"""
import argparse
import json
import os
import sqlite3
import time
from contextlib import closing
from pathlib import Path
import preflight_carrera as w
from identidad_carrera import CareerAdvisor, registered_reference, result
from registro_diario_nativo import checked_plan
from wdp_read_guard_0978 import BoundedDisk


def check_rows(db):
    return [dict(r) for r in db.execute('SELECT * FROM checkpoint ORDER BY sha')]


def reference_from_plan(db, path):
    plan=checked_plan(w.pf.read(path))
    row=db.execute('SELECT * FROM checkpoint WHERE sha=?',(plan['checkpoint'],)).fetchone()
    w.require(row is not None and row['career']==plan['career'],'Plan sin checkpoint registrado')
    snapshot=dict(schema=1,build=plan['build'],game_date=plan['date'],saves_loaded=plan['loads'],players=plan['baseline'])
    return registered_reference(row,snapshot)


def advise_with_retry(db, saves, live, latest, guard, trace, scan, refs, disk, event_reader=None, preferred=None, record=None):
    """One fresh retry only for a population-hash mismatch, never a new load.
    Re-run the entire file gate; do not reuse a candidate or weaken comparisons.
    """
    attempts=[]; original_rows=check_rows(db); original_inventory=None
    advisor=CareerAdvisor(trace,references=refs,scan=scan,multifactor=event_reader is not None,event_reader=event_reader)
    for number in (1,2):
        guard()
        rows=check_rows(db)
        if rows!=original_rows:
            return result('BLOCKED_RETRY_REGISTRY_CHANGED',attempts=attempts)
        gate=w.match_registry(db,saves,live,decode_file=disk.decode,read_header=disk.header,scan=scan,preferred_name=preferred() if preferred else None)
        if latest() is None or gate['status'] not in ('REGISTERED_POPULATION_CANDIDATE','REGISTRY_CONFLICT','UNREGISTERED_POPULATION_CANDIDATE','AMBIGUOUS_SAVED_POPULATION'):
            return result('BLOCKED_FILE_GATE',file_gate=gate['status'],uncertain=gate.get('uncertain',[]),error=gate.get('error'),differences=gate.get('differences'),attempts=attempts)
        if number==1:original_inventory=gate['inventory']
        elif gate['inventory']!=original_inventory:
            return result('BLOCKED_RETRY_FILES_CHANGED',attempts=attempts)
        r=advisor.inspect(db,saves,gate,live,first=latest(),rows=rows,disk=disk)
        guard()
        attempts.append(dict(attempt=number,status=r['status'],snapshot_mismatch=r.get('snapshot_mismatch')))
        if number==1 and r['status']=='BLOCKED_SNAPSHOT_CHANGED' and set(r.get('snapshot_mismatch',{}))=={'population'}:
            trace('retry_full_gate_population_mismatch')
            continue
        r['attempts']=attempts
        if record is not None:
            r['observation_recording']=record(gate,r)
        return r
    raise AssertionError('Retry bound')


def inspect(folder, *, plans=(), record_observation=False):
    w.require(os.name=='nt','Diagnostico en vivo requiere Windows')
    cfg=w.pf.read(folder/'menu_config.json'); exe=Path(cfg['probe']).resolve(); saves=Path(cfg['saves']).resolve()
    w.require(w.sha_file(exe)[0]==w.pf.READER_SHA,'Lector distinto del autorizado')
    ch=w.pf.read(folder/'menu_sesion.json')
    def guard():
        now=w.pf.read(folder/'menu_sesion.json')
        w.require(w.challenge_valid(now,w.now()) and w.single_game(now['pid']) and w.session(now)==w.session(ch),'Sesion cambiada o no vigente')
    latest=None
    def live():
        nonlocal latest
        guard();s=w.probe(exe,ch['pid']);guard()
        w.require(s['saves_loaded']==ch['loads'],'Carga cambiada')
        latest=s; return s
    started=time.monotonic()
    def trace(stage,**fields):
        print(f"[WDP +{time.monotonic()-started:.1f}s] {stage} {fields.get('file','')} {fields.get('distinct','')}",flush=True)
    def scan(path):
        trace('inventory_start'); inv=w.inventory(path);trace('inventory_ok',distinct=len(inv));return inv
    with closing(sqlite3.connect((folder/'carreras.sqlite3').resolve().as_uri()+'?mode=ro',uri=True)) as db:
        db.row_factory=sqlite3.Row
        db.execute('PRAGMA query_only=ON')
        refs=[reference_from_plan(db,p) for p in plans]
        disk=BoundedDisk(trace)
        from identidad_multifactor import event_hint, preferred_name
        from eventos_guardado import same_observer_cursor
        def event_reader(gate):
            try:
                current=w.pf.read(folder/'menu_sesion.json')
                if not same_observer_cursor(ch,current):return None
                hint=event_hint(folder/'wdp_eventos_guardado.jsonl',gate,lambda:w.pf.read(folder/'menu_sesion.json'),w.now)
                guard()
                return hint if same_observer_cursor(ch,w.pf.read(folder/'menu_sesion.json')) else None
            except (OSError,ValueError,TypeError,KeyError,AttributeError):return None
        def preferred():
            try:
                current=w.pf.read(folder/'menu_sesion.json')
                if not same_observer_cursor(ch,current):return None
                name=preferred_name(folder/'wdp_eventos_guardado.jsonl',lambda:w.pf.read(folder/'menu_sesion.json'),w.now)
                guard()
                return name if same_observer_cursor(ch,w.pf.read(folder/'menu_sesion.json')) else None
            except (OSError,ValueError,TypeError,KeyError,AttributeError):return None
        def record(gate,advice):
            from registro_observado import capture_multifactor, local_observation_folder
            target=local_observation_folder()
            if any(target.resolve().is_relative_to(p.resolve()) for p in (folder,saves)):
                raise ValueError('Destino de observaciones no aislado')
            return capture_multifactor(target,db,gate,advice,folder/'wdp_eventos_guardado.jsonl',
                                       lambda:w.pf.read(folder/'menu_sesion.json'),ch,w.now,guard)
        r=advise_with_retry(db,saves,live,lambda:latest,guard,trace,scan,refs,disk,event_reader,preferred,
                            record=record if record_observation else None)
        guard()
        from fecha_anual import calendar_from_advice
        calendar=calendar_from_advice(db,r,latest['game_date'] if latest else None,folder/'fecha_anual.json')
        if calendar is not None:r['candidate_calendar']=calendar
        guard()
        r.update(schema=1,scope='read_only_career_advisory',loads=ch['loads'],date=latest['game_date'] if latest else None,elapsed_seconds=round(time.monotonic()-started,1))
        return r


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--folder',type=Path,default=w.pf.PLUGIN)
    p.add_argument('--reference-plan',action='append',type=Path,default=[])
    p.add_argument('--output',type=Path)
    p.add_argument('--record-observation',action='store_true',help='Conservar observacion candidata en AppData separado; nunca en el registro de produccion')
    a=p.parse_args()
    if a.output and a.output.exists():p.error('El informe debe ser un archivo nuevo')
    try:r=inspect(a.folder,plans=a.reference_plan,record_observation=a.record_observation)
    except (Exception,KeyboardInterrupt) as e:r=result('BLOCKED_DIAGNOSTIC',error=str(e)[:350])
    raw=json.dumps(r,indent=2,ensure_ascii=True)
    if a.output:
        with a.output.open('x',encoding='utf-8') as f:f.write(raw+'\n')
    print(raw)
    return int(r['status'].startswith('BLOCKED'))

if __name__=='__main__':raise SystemExit(main())
