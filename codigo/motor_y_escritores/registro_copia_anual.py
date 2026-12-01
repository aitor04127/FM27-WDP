"""Persistent per-career annual ledger for explicitly supervised COPY trials.
A verified copy is not production authorization or proof of native identity.
Do not import the fixed Girona rehearsal as a real career application.
"""
import json
import sqlite3
from pathlib import Path
from registro_diario_nativo import checked_plan, check_preflight, classify_journal, FLAGS
from registro_0980 import canonical, require
from transaccion_anual import birth, population, apply_expected
from persistencia_anual import disk_audit, sha

SCHEMA='''CREATE TABLE IF NOT EXISTS registered_copy_cycles(
career TEXT NOT NULL, cycle_year INTEGER NOT NULL, plan_sha TEXT NOT NULL UNIQUE,
checkpoint TEXT NOT NULL, plan TEXT NOT NULL, preflight TEXT NOT NULL,
state TEXT NOT NULL CHECK(state IN ('RESERVED','HELD_PENDING_PERSISTENCE','RESTORED_BLOCKED','RECOVERY_REQUIRED','COPY_VERIFIED')),
journal TEXT, result_sha TEXT UNIQUE, receipt TEXT,
PRIMARY KEY(career,cycle_year),
CHECK((state='COPY_VERIFIED' AND result_sha IS NOT NULL AND receipt IS NOT NULL) OR
(state!='COPY_VERIFIED' AND result_sha IS NULL AND receipt IS NULL)));'''


def lineage(reg,plan):
    cid=plan['career'];ck=plan['checkpoint'];seen=set();prev=plan['date'];first=True
    enabled=reg.execute('SELECT enabled FROM career WHERE id=?',(cid,)).fetchone()
    require(enabled is not None and enabled[0]==1,'Carrera no habilitada')
    while ck is not None:
        require(ck not in seen,'Ciclo en ascendencia')
        row=reg.execute('SELECT career,parent,date,build,count FROM checkpoint WHERE sha=?',(ck,)).fetchone()
        require(row is not None and row[0]==cid and row[2]<=prev and row[3]==plan['build'],'Ascendencia no registrada o incompatible')
        if first:
            require(row[2]==plan['date'] and row[4]==len(plan['baseline']),'Checkpoint no coincide')
            first=False
        seen.add(ck);prev=row[2];ck=row[1]
    require(bool(seen),'Cadena vacia')
    return seen

class CopyCycleLedger:
    def __init__(self,path):
        path=Path(path);require(path.name=='registered_copy_cycles.sqlite3','Base exclusiva de copias requerida')
        self.db=sqlite3.connect(path,timeout=10,isolation_level=None)
        try:
            self.db.execute('PRAGMA synchronous=FULL')
            names={r[0] for r in self.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            require(names<={'registered_copy_cycles'},'Base ajena')
            self.db.execute(SCHEMA)
        except BaseException:self.db.close();raise
    def close(self):self.db.close()
    def _status(self,plan,chain,reg):
        prior=self.db.execute('SELECT cycle_year,state,result_sha,plan,receipt FROM registered_copy_cycles WHERE career=? ORDER BY cycle_year DESC',(plan['career'],)).fetchall()
        if any(r[1]!='COPY_VERIFIED' for r in prior):return 'BLOCKED_EXISTING_UNRESOLVED_TRANSACTION'
        if prior and plan['cycle_year']<=prior[0][0]:return 'BLOCKED_CYCLE_ALREADY_VERIFIED'
        if prior and prior[0][2] not in chain:return 'BLOCKED_RESULT_NOT_IN_LINEAGE'
        if prior:
            # Even a manually declared descendant must preserve previous applied PA
            # for surviving identities; unknown/conflicting values block conservatively.
            prev=json.loads(prior[0][3]);live={p['uid']:p for p in plan['baseline']}
            # Reuse the exact read-only link check from the menu, even when the
            # motor is tested independently. The menu directory is trusted source.
            import sys
            menu=Path(__file__).resolve().parents[1]/'menu_0982'
            if str(menu) not in sys.path:sys.path.append(str(menu))
            from estado_ciclo_copia import linked_receipt
            if not linked_receipt(reg,plan['career'],prior[0][0],prev['plan_sha'],prev['checkpoint'],prior[0][2],prior[0][4]):return 'BLOCKED_COPY_LINK_REQUIRED'
            for t in prev['changes']:
                p=live.get(t['uid'])
                if p is not None and (birth(p)!=t['birth'] or p['potentialAbility']!=t['new_pa']):return 'BLOCKED_PREVIOUS_PA_MISMATCH'
        return 'AVAILABLE_COPY_TRIAL'
    def status(self,plan,reg):
        checked_plan(plan);return self._status(plan,lineage(reg,plan),reg)
    def reserve(self,plan,receipt,reg):
        checked_plan(plan);check_preflight(plan,receipt);chain=lineage(reg,plan)
        self.db.execute('BEGIN IMMEDIATE')
        try:
            status=self._status(plan,chain,reg)
            if status=='AVAILABLE_COPY_TRIAL':
                self.db.execute('INSERT INTO registered_copy_cycles VALUES(?,?,?,?,?,?,?,NULL,NULL,NULL)',(plan['career'],plan['cycle_year'],plan['plan_sha'],plan['checkpoint'],canonical(plan),canonical(receipt),'RESERVED'))
                status='RESERVED_STAGING_ONLY'
            self.db.commit();return dict(status=status,plan_sha=plan['plan_sha'],**FLAGS)
        except BaseException:self.db.rollback();raise
    def record_journal(self,plan,rows):
        checked_plan(plan);state=classify_journal(plan,rows);raw=canonical(rows)
        self.db.execute('BEGIN IMMEDIATE')
        try:
            old=self.db.execute('SELECT plan,state,journal FROM registered_copy_cycles WHERE plan_sha=?',(plan['plan_sha'],)).fetchone()
            require(old is not None and old[0]==canonical(plan),'Reserva no coincide')
            if old[1]=='RESERVED':self.db.execute('UPDATE registered_copy_cycles SET state=?,journal=? WHERE plan_sha=?',(state,raw,plan['plan_sha']))
            else:require(old[1]==state and old[2]==raw,'Diario ya terminal o incompatible')
            self.db.commit();return dict(status=state,applied=False,plan_sha=plan['plan_sha'],**FLAGS)
        except BaseException:self.db.rollback();raise
    def verify_copy(self,plan,rows,original,result,post,*,readback_confirmed=False,reader=None):
        # Must see a new load and the full expected live CA/PA/birth population,
        # not just the previously held state. The loaded filename remains operator-declared.
        from extraer_temporada import read_save
        reader=reader or read_save
        checked_plan(plan);require(classify_journal(plan,rows)=='HELD_PENDING_PERSISTENCE','Diario no confirma retencion')
        require(readback_confirmed is True and post['build']==plan['build'] and post['game_date']==plan['date'] and post['saves_loaded']>plan['loads'],'Recarga no confirmada')
        initial=population(dict(schema=1,build=plan['build'],game_date=plan['date'],saves_loaded=plan['loads'],players=plan['baseline']))
        compact=lambda ps:{u:(birth(p),p['currentAbility'],p['potentialAbility']) for u,p in ps.items()}
        require(compact(population(post))==compact(apply_expected(initial,plan['changes'])),'Poblacion tras recarga distinta')
        require(not original.samefile(result),'Resultado alias del original')
        h1,h2=sha(original),sha(result)
        require(h1==plan['checkpoint'] and h2!=h1,'Huellas distintas del plan')
        a,b=reader(original,False),reader(result,False)
        require((a['sha'],b['sha'])==(h1,h2),'Lectura de disco incompatible')
        disk=disk_audit(plan,a,b)
        require((sha(original),sha(result))==(h1,h2),'Guardados modificados durante verificacion')
        receipt=dict(schema=1,status='COPY_VERIFIED',career=plan['career'],cycle_year=plan['cycle_year'],plan_sha=plan['plan_sha'],checkpoint=h1,result_sha=h2,disk=disk,loaded_filename_operator_confirmed=True,native_save_identity_verified=False,production_eligible=False,applied=False,write_authorized=False,game_writes_by_ledger=0)
        self.db.execute('BEGIN IMMEDIATE')
        try:
            old=self.db.execute('SELECT plan,state,journal,result_sha,receipt FROM registered_copy_cycles WHERE plan_sha=?',(plan['plan_sha'],)).fetchone()
            require(old is not None and old[0]==canonical(plan) and old[2]==canonical(rows),'Reserva/diario no coinciden')
            if old[1]=='HELD_PENDING_PERSISTENCE':self.db.execute("UPDATE registered_copy_cycles SET state='COPY_VERIFIED',result_sha=?,receipt=? WHERE plan_sha=?",(h2,canonical(receipt),plan['plan_sha']))
            else:require(old[1]=='COPY_VERIFIED' and old[3]==h2 and old[4]==canonical(receipt),'Confirmacion incompatible')
            self.db.commit();return receipt
        except BaseException:self.db.rollback();raise
