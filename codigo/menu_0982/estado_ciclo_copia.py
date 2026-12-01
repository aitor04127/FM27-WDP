"""Read-only inspection of experimental copy cycles, never production history."""
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from registro import ancestors, hex_valid

FLAGS=dict(write_authorized=False,permanent_write_authorized=False,applied_ledger_verified=False,production_eligible=False,game_writes=0)
STATES={'RESERVED','HELD_PENDING_PERSISTENCE','RESTORED_BLOCKED','RECOVERY_REQUIRED','COPY_VERIFIED'}


def inspect_cycle(path,reg,state,schedule):
    def result(status,**kw):return dict(status=status,career=state.get('career'),cycle_year=schedule.get('cycle_year'),**kw,**FLAGS)
    if schedule.get('status')!='DATE_REACHED_READ_ONLY':return result('NOT_DUE')
    try:
        year=schedule['cycle_year'];cid=state['career']
        if type(year) is not int or (schedule.get('career'),schedule.get('checkpoint'))!=(cid,state['checkpoint']):raise ValueError('Ciclo no vinculado')
        chain=ancestors(reg,state['checkpoint'])
        if not chain or any(x['career']!=cid for x in chain):raise ValueError('Cadena ajena')
        if path is None:return result('COPY_LEDGER_NOT_CONFIGURED')
        path=Path(path)
        if path.name!='registered_copy_cycles.sqlite3':raise ValueError('Base ajena')
        if not path.exists():return result('NO_COPY_LEDGER')
        # Never create, migrate or update this database from the menu.
        with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True,timeout=2)) as db:
            db.execute('PRAGMA query_only=ON')
            names={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if names!={'registered_copy_cycles'}:raise ValueError('Esquema incompatible')
            rows=db.execute('SELECT cycle_year,state,plan_sha,checkpoint,result_sha,receipt FROM registered_copy_cycles WHERE career=? ORDER BY cycle_year DESC',(cid,)).fetchall()
        for y,st,ph,ck,rh,raw in rows:
            if type(y) is not int or st not in STATES:raise ValueError('Estado desconocido')
            hex_valid(ph);hex_valid(ck)
            if st=='COPY_VERIFIED':
                hex_valid(rh);r=json.loads(raw)
                if (r.get('status'),r.get('career'),r.get('cycle_year'),r.get('plan_sha'),r.get('checkpoint'),r.get('result_sha'))!=('COPY_VERIFIED',cid,y,ph,ck,rh) or any(r.get(k) is not False for k in ('applied','production_eligible','write_authorized','native_save_identity_verified')):raise ValueError('Recibo de copia incoherente')
            elif rh is not None or raw is not None:raise ValueError('Recibo inesperado')
        if any(r[1]!='COPY_VERIFIED' for r in rows):
            p=next(r for r in rows if r[1]!='COPY_VERIFIED');return result('BLOCKED_EXISTING_UNRESOLVED_TRANSACTION',existing_year=p[0],transaction_state=p[1])
        if not rows:return result('NO_COPY_CYCLE')
        latest=rows[0];extra=dict(existing_year=latest[0],result_sha=latest[4])
        if year<=latest[0]:return result('BLOCKED_CYCLE_ALREADY_VERIFIED',**extra)
        if latest[4] not in {x['sha'] for x in chain}:return result('BLOCKED_RESULT_NOT_IN_LINEAGE',**extra)
        return result('COPY_LINEAGE_CANDIDATE',**extra)
    except (OSError,ValueError,TypeError,KeyError,AttributeError,sqlite3.Error) as e:
        return result('BLOCKED_COPY_LEDGER_ERROR',error=str(e)[:300])
