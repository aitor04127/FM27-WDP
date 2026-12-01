"""Durable staging ledger for the native annual transaction.
No FM access, no authorization, no applied state. A held journal is NOT persistence.
Use a new dedicated database, never the existing rehearsal or career databases.
"""
import json
import sqlite3
from pathlib import Path
from transaccion_anual import native_digest, population, apply_expected, ordered, require, BUILD
from registro_0980 import targets, canonical

FLAGS = dict(write_authorized=False, permanent_write_authorized=False, game_writes_by_ledger=0)


def checked_plan(plan):
    require(isinstance(plan, dict) and plan.get('scope')=='ANNUAL_PA_PREFLIGHT_ONLY'
            and plan.get('schema')==1 and plan.get('build')==BUILD
            and all(plan.get(k) is False for k in ('write_authorized','permanent_write_authorized','native_save_identity_verified')),
            'Contrato incompatible')
    raw=dict(plan); h=raw.pop('plan_sha')
    require(native_digest(raw)==h, 'Huella del plan distinta')
    require(type(plan['cycle_year']) is int and 1900<=plan['cycle_year']<=9999 and plan['batch_limit']==256,'Ciclo o lote invalido')
    import uuid, datetime as dt
    require(str(uuid.UUID(plan['career']))==plan['career'],'Carrera invalida')
    require(type(plan['date']) is int and type(plan['loads']) is int and plan['loads']>0,'Sesion invalida')
    date=dt.datetime.strptime(str(plan['date']),'%Y%m%d').date()
    due=dt.date.fromisoformat(plan['due_date'])
    require(due.year==plan['cycle_year'] and due<=date and date.year<=due.year+1,'Fecha de ciclo invalida')
    require(isinstance(plan['checkpoint'],str) and len(plan['checkpoint'])==64 and all(c in '0123456789abcdef' for c in plan['checkpoint']),'Checkpoint invalido')
    before=population(dict(schema=1,build=BUILD,game_date=plan['date'],saves_loaded=plan['loads'],players=plan['baseline']))
    rows=plan['changes'];require(isinstance(rows,list) and 0<len(rows)<=len(before),'Objetivos invalidos')
    validated=[]
    for i in range(0,len(rows),256):validated.extend(targets(rows[i:i+256]))
    require(len({t['uid'] for t in validated})==len(rows),'Objetivos duplicados')
    require(rows==sorted(validated,key=lambda r:r['uid']),'Orden de objetivos incompatible')
    require(native_digest(ordered(apply_expected(before,rows)))==plan['expected_sha'],'Poblacion esperada distinta')
    return plan


def check_preflight(plan, receipt):
    require(receipt.get('status')=='ANNUAL_LIVE_PREFLIGHT_MATCH'
            and receipt.get('plan_sha')==plan['plan_sha']
            and receipt.get('players')==len(plan['baseline'])
            and receipt.get('targets')==len(plan['changes'])
            and receipt.get('batches')==(len(plan['changes'])+255)//256
            and type(receipt.get('writes')) is int and receipt['writes']==0
            and all(receipt.get(k) is False for k in ('native_save_identity_verified','write_authorized','permanent_write_authorized')),
            'Preflight incompatible; no reservar')


def classify_journal(plan, rows):
    """Strict completed-record parsing. Missing/mismatched terminal stays pending."""
    require(isinstance(rows,list) and rows and all(isinstance(r,dict) for r in rows),'Diario invalido')
    start=dict(status='ANNUAL_INTENT_START',plan_sha=plan['plan_sha'],career=plan['career'],cycle_year=plan['cycle_year'],checkpoint=plan['checkpoint'],targets=len(plan['changes']),expected_sha=plan['expected_sha'],applied=False)
    require(rows[0]==start,'Inicio de diario incompatible')
    intents=[dict(status='INTENT',uid=t['uid'],field='pa',old=t['pa'],new=t['new_pa']) for t in plan['changes']]
    if len(rows)==1:return 'RECOVERY_REQUIRED'
    terminal=rows[-1];status=terminal.get('status')
    if status=='INTENT':
        require(rows[1:]==intents[:len(rows)-1],'Intenciones incompatibles')
        return 'RECOVERY_REQUIRED'
    require(rows[1:-1]==intents[:len(rows)-2],'Intenciones incompatibles')
    require(terminal.get('applied') is False and terminal.get('plan_sha')==plan['plan_sha'],'Recibo terminal incompatible')
    if status=='ANNUAL_HELD_NOT_PERSISTED':
        require(rows[1:-1]==intents and terminal==dict(status=status,plan_sha=plan['plan_sha'],targets=len(intents),expected_sha=plan['expected_sha'],applied=False),'Lectura final incompleta')
        return 'HELD_PENDING_PERSISTENCE'
    require(status in ('ANNUAL_RESTORED_VERIFIED','ANNUAL_RECOVERY_REQUIRED') and set(terminal)=={'status','plan_sha','attempted','applied','error'} and type(terminal['attempted']) is int and terminal['attempted']==len(rows)-2 and isinstance(terminal['error'],str),'Recibo de restauracion incompatible')
    # Even verified restoration needs manual review before any retry.
    return 'RESTORED_BLOCKED' if status=='ANNUAL_RESTORED_VERIFIED' else 'RECOVERY_REQUIRED'


SCHEMA="""CREATE TABLE IF NOT EXISTS native_annual_staging(
career TEXT NOT NULL, cycle_year INTEGER NOT NULL, plan_sha TEXT NOT NULL UNIQUE,
plan TEXT NOT NULL, preflight TEXT NOT NULL, state TEXT NOT NULL CHECK(state IN
('RESERVED','HELD_PENDING_PERSISTENCE','RESTORED_BLOCKED','RECOVERY_REQUIRED')),
journal TEXT, PRIMARY KEY(career,cycle_year));"""

class NativeStagingLedger:
    def __init__(self,path):
        path=Path(path);require(path.name.startswith('native_annual_staging') and path.suffix=='.sqlite3','Usar base exclusiva de staging nativo')
        self.db=sqlite3.connect(path,timeout=10,isolation_level=None)
        try:
            self.db.execute('PRAGMA synchronous=FULL')
            names={r[0] for r in self.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            require(names<={'native_annual_staging'},'Base ajena')
            self.db.execute(SCHEMA)
        except BaseException:self.db.close();raise
    def close(self):self.db.close()
    def reserve(self,plan,receipt):
        checked_plan(plan);check_preflight(plan,receipt)
        self.db.execute('BEGIN IMMEDIATE')
        try:
            previous=self.db.execute('SELECT state FROM native_annual_staging WHERE career=?',(plan['career'],)).fetchone()
            if previous:status='BLOCKED_EXISTING_UNRESOLVED_TRANSACTION'
            else:
                self.db.execute('INSERT INTO native_annual_staging VALUES(?,?,?,?,?,?,NULL)',(plan['career'],plan['cycle_year'],plan['plan_sha'],canonical(plan),canonical(receipt),'RESERVED'))
                status='RESERVED_STAGING_ONLY'
            self.db.commit();return dict(status=status,plan_sha=plan['plan_sha'],**FLAGS)
        except BaseException:self.db.rollback();raise
    def record_journal(self,plan,rows):
        checked_plan(plan);state=classify_journal(plan,rows);raw=canonical(rows)
        self.db.execute('BEGIN IMMEDIATE')
        try:
            old=self.db.execute('SELECT plan,state,journal FROM native_annual_staging WHERE career=? AND cycle_year=? AND plan_sha=?',(plan['career'],plan['cycle_year'],plan['plan_sha'])).fetchone()
            require(old is not None and old[0]==canonical(plan),'Reserva no coincide')
            if old[1]=='RESERVED':self.db.execute('UPDATE native_annual_staging SET state=?,journal=? WHERE plan_sha=?',(state,raw,plan['plan_sha']))
            else:require(old[1]==state and old[2]==raw,'Diario terminal distinto; revision manual')
            self.db.commit();return dict(status=state,applied=False,plan_sha=plan['plan_sha'],**FLAGS)
        except BaseException:self.db.rollback();raise
