"""Read-only inspection of experimental copy cycles, never production history."""
import json
import hashlib
import sqlite3
from contextlib import closing
from pathlib import Path
from registro import ancestors, hex_valid

FLAGS=dict(write_authorized=False,permanent_write_authorized=False,applied_ledger_verified=False,production_eligible=False,game_writes=0)
STATES={'RESERVED','HELD_PENDING_PERSISTENCE','RESTORED_BLOCKED','RECOVERY_REQUIRED','COPY_VERIFIED'}



def linked_receipt(reg,cid,year,plan_sha,checkpoint,result_sha,raw_receipt):
    """Only a local, explicitly confirmed copy link counts; never an applied event."""
    if not reg.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='verified_copy_link'").fetchone():return False
    row=reg.execute('SELECT checkpoint,result_sha,plan_sha,evidence_json FROM verified_copy_link WHERE career=? AND cycle_year=?',(cid,year)).fetchone()
    if row is None:return False
    if tuple(row[:3])!=(checkpoint,result_sha,plan_sha):raise ValueError('Vinculo de copia ajeno')
    receipt=json.loads(raw_receipt);e=json.loads(row[3]);digest=hashlib.sha256(json.dumps(receipt,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()).hexdigest()
    if (e.get('schema'),e.get('status'),e.get('career'),e.get('cycle_year'),e.get('checkpoint'),e.get('result_sha'),e.get('plan_sha'),e.get('receipt_sha'))!=(1,'VERIFIED_COPY_LINKED_READ_ONLY',cid,year,checkpoint,result_sha,plan_sha,digest) or e.get('user_declared') is not True or any(e.get(k) is not False for k in ('applied','production_eligible','write_authorized','permanent_write_authorized','native_save_identity_verified','native_lineage_verified')) or type(e.get('game_writes')) is not int or e['game_writes']!=0:raise ValueError('Evidencia de vinculo incompatible')
    ck=reg.execute('SELECT career,parent,provenance FROM checkpoint WHERE sha=?',(result_sha,)).fetchone()
    if ck is None or tuple(ck)!=(cid,checkpoint,'explicit_descendant'):raise ValueError('Ascendencia de resultado incompatible')
    return True


def read_cycle_rows(path,cid):
    """Shared read-only inspection; never opens the writer ledger class."""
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
    return rows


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
        rows=read_cycle_rows(path,cid)
        if any(r[1]!='COPY_VERIFIED' for r in rows):
            p=next(r for r in rows if r[1]!='COPY_VERIFIED');return result('BLOCKED_EXISTING_UNRESOLVED_TRANSACTION',existing_year=p[0],transaction_state=p[1])
        if not rows:return result('NO_COPY_CYCLE')
        latest=rows[0];extra=dict(existing_year=latest[0],result_sha=latest[4])
        if year<=latest[0]:return result('BLOCKED_CYCLE_ALREADY_VERIFIED',**extra)
        if latest[4] not in {x['sha'] for x in chain}:return result('BLOCKED_RESULT_NOT_IN_LINEAGE',**extra)
        if not linked_receipt(reg,cid,latest[0],latest[2],latest[3],latest[4],latest[5]):return result('BLOCKED_COPY_LINK_REQUIRED',**extra)
        return result('COPY_LINEAGE_CANDIDATE',**extra)
    except (OSError,ValueError,TypeError,KeyError,AttributeError,sqlite3.Error) as e:
        return result('BLOCKED_COPY_LEDGER_ERROR',error=str(e)[:300])


def inspect_candidate_cycle(path,reg,calendar):
    """Historical copy evidence for a conditional calendar, never an operative gate."""
    base=dict(scope='candidate_copy_history_only',native_save_identity_verified=False,
              native_lineage_verified=False,registration_authorized=False,ui_authorized=False,
              live_state_verified=False,**FLAGS)
    def result(status,**kw):return dict(base,status=status,**kw)
    try:
        if calendar.get('status')!='CONDITIONAL_CALENDAR_ONLY':return result('WAITING_CONDITIONAL_CALENDAR')
        if any(calendar.get(k) is not False for k in ('write_authorized','registration_authorized','native_save_identity_verified','native_lineage_verified','applied_ledger_verified','ui_authorized')) or type(calendar.get('game_writes')) is not int or calendar['game_writes']!=0 or type(calendar.get('production_eligible')) is not int or calendar['production_eligible']!=0:
            raise ValueError('Calendario no seguro')
        cid=calendar['career_candidate'];sha=hex_valid(calendar['file_candidate_sha']);year=calendar['calendar_if_same_career']['cycle_year']
        if not isinstance(cid,str) or not cid:raise ValueError('Carrera candidata invalida')
        if year is None and calendar.get('date_reached_if_same_career') is False:return result('CANDIDATE_CYCLE_NOT_DUE')
        if type(year) is not int or not 1900<=year<=9999 or calendar.get('date_reached_if_same_career') is not True:raise ValueError('Ciclo candidato invalido')
        if path is None:return result('EXPERIMENTAL_LEDGER_NOT_CONFIGURED')
        path=Path(path)
        if path.name!='registered_copy_cycles.sqlite3' or path.is_symlink():raise ValueError('Base ajena')
        if not path.is_file():return result('EXPERIMENTAL_LEDGER_NOT_FOUND')
        rows=read_cycle_rows(path,cid)
        if len({r[0] for r in rows})!=len(rows):raise ValueError('Ciclos duplicados')
        for y,st,ph,ck,rh,raw in rows:
            origin=reg.execute('SELECT career,date,count FROM checkpoint WHERE sha=?',(ck,)).fetchone()
            if origin is None or origin[0]!=cid:raise ValueError('Checkpoint experimental ajeno')
            if st=='COPY_VERIFIED':
                receipt=json.loads(raw)
                if type(receipt.get('schema')) is not int or receipt['schema']!=1 or receipt.get('loaded_filename_operator_confirmed') is not True or type(receipt.get('game_writes_by_ledger')) is not int or receipt['game_writes_by_ledger']!=0 or rh==ck:raise ValueError('Recibo experimental incompatible')
                disk=receipt['disk'];m,n,u,c,ca,up,down,net=(disk[k] for k in ('matched','native_players','native_not_decoded','changed','ca_changes','up','down','net_pa'))
                if any(type(x) is not int for x in (m,n,u,c,ca,up,down,net)) or not (n==origin[2] and n==m+u and u>=0 and m*100>=95*n and 0<c<=m and ca==0 and up>=0 and down>=0 and up+down==c):raise ValueError('Auditoria de disco experimental incoherente')
        unresolved=next((r for r in rows if r[1]!='COPY_VERIFIED'),None)
        if unresolved:return result('CANDIDATE_EXPERIMENTAL_UNRESOLVED',existing_year=unresolved[0],transaction_state=unresolved[1])
        if not rows:return result('NO_EXPERIMENTAL_HISTORY_FOR_CANDIDATE')
        latest=rows[0];extra=dict(existing_year=latest[0],result_sha=latest[4],plan_sha=latest[2],experimental_repeat_blocked_if_same_career=year<=latest[0])
        exact=next((r for r in rows if r[4]==sha),None)
        if exact:
            origin=reg.execute('SELECT date FROM checkpoint WHERE sha=?',(exact[3],)).fetchone()
            if str(origin[0])!=calendar['calendar_if_same_career']['game_date'].replace('-',''):raise ValueError('Fecha de resultado experimental incompatible')
            extra.update(matching_result_year=exact[0],matching_result_sha=exact[4],matching_plan_sha=exact[2])
            return result('EXACT_EXPERIMENTAL_RESULT_VERIFIED' if year<=latest[0] else 'FUTURE_CYCLE_REQUIRES_VERIFIED_LINEAGE',**extra)
        return result('EXPERIMENTAL_CYCLE_EXISTS_OTHER_FILE' if year<=latest[0] else 'FUTURE_CYCLE_REQUIRES_VERIFIED_LINEAGE',**extra)
    except (OSError,ValueError,TypeError,KeyError,AttributeError,sqlite3.Error) as e:
        return result('BLOCKED_CANDIDATE_COPY_HISTORY',error=str(e)[:300])
