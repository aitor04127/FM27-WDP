"""Enroll a verified supervised-copy result in its original career, never production.
No writes to FM or saves. The local operator still confirms the loaded filename.
The receipt and checkpoint are committed together; the copy ledger remains immutable.
"""
import json
import sqlite3
from contextlib import closing
from pathlib import Path
import preflight_carrera as w
from registro import ancestors, connect, snapshot_state, hex_valid
from lectura_guardado import compare, decode
from registro_diario_nativo import checked_plan, check_preflight, classify_journal
from transaccion_anual import population, apply_expected, native_digest

FLAGS=dict(applied=False,production_eligible=False,write_authorized=False,
           permanent_write_authorized=False,native_save_identity_verified=False,
           native_lineage_verified=False,game_writes=0)

LINK_SCHEMA='''CREATE TABLE IF NOT EXISTS verified_copy_link(
 career TEXT NOT NULL REFERENCES career(id),cycle_year INTEGER NOT NULL,
 checkpoint TEXT NOT NULL REFERENCES checkpoint(sha),result_sha TEXT NOT NULL UNIQUE REFERENCES checkpoint(sha),
 plan_sha TEXT NOT NULL UNIQUE,evidence_json TEXT NOT NULL,
 PRIMARY KEY(career,cycle_year));'''


def require(ok,msg):
    if not ok: raise ValueError(msg)


def find_verified(path, result_sha):
    """Never creates a database. Fail closed on incompatible existing ledger."""
    hex_valid(result_sha);path=Path(path)
    require(path.name=='registered_copy_cycles.sqlite3','Registro de copias ajeno')
    if not path.exists():return None
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True,timeout=10)) as db:
        db.execute('PRAGMA query_only=ON')
        require(db.execute('PRAGMA quick_check').fetchall()==[('ok',)],'Registro de copias dañado')
        names={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        require(names=={'registered_copy_cycles'},'Esquema de copias incompatible')
        rows=db.execute('SELECT career,cycle_year,plan_sha,checkpoint,plan,preflight,state,journal,receipt FROM registered_copy_cycles WHERE result_sha=?',(result_sha,)).fetchall()
        require(len(rows)<=1,'Resultado ambiguo')
        if not rows:return None
        cid,y,ph,ck,p,r,st,j,proof=rows[0]
        require(st=='COPY_VERIFIED','Resultado sin persistencia verificada')
        plan,pre,journal,receipt=map(json.loads,(p,r,j,proof))
        checked_plan(plan);check_preflight(plan,pre)
        require(classify_journal(plan,journal)=='HELD_PENDING_PERSISTENCE','Diario de copia incompatible')
        require((cid,y,ph,ck)==(plan['career'],plan['cycle_year'],plan['plan_sha'],plan['checkpoint']),'Reserva de copia distinta')
        require((receipt.get('schema'),receipt.get('status'),receipt.get('career'),receipt.get('cycle_year'),receipt.get('plan_sha'),receipt.get('checkpoint'),receipt.get('result_sha'))==(1,'COPY_VERIFIED',cid,y,ph,ck,result_sha),'Recibo de copia distinto')
        require(receipt.get('loaded_filename_operator_confirmed') is True and all(receipt.get(k) is False for k in ('applied','production_eligible','write_authorized','native_save_identity_verified')) and type(receipt.get('game_writes_by_ledger')) is int and receipt['game_writes_by_ledger']==0,'Recibo no experimental')
        disk=receipt['disk'];changes=plan['changes'];delta=[t['new_pa']-t['pa'] for t in changes]
        require(all(type(disk.get(k)) is int and disk[k]==v for k,v in dict(native_players=len(plan['baseline']),changed=len(changes),ca_changes=0,up=sum(d>0 for d in delta),down=sum(d<0 for d in delta),net_pa=sum(delta)).items()),'Auditoria de disco incompatible')
        require(type(disk.get('matched')) is int and len(changes)<=disk['matched']<=len(plan['baseline']) and disk['matched']*100>=95*len(plan['baseline']) and disk.get('native_not_decoded')==len(plan['baseline'])-disk['matched'],'Cobertura de auditoria incompatible')
        require(db.execute('SELECT 1 FROM registered_copy_cycles WHERE career=? AND cycle_year>?',(cid,y)).fetchone() is None,'Existe ciclo posterior; no adoptar una rama anterior')
        return dict(plan=plan,receipt=receipt,preflight_sha=native_digest(pre),journal_sha=native_digest(journal))


def register_verified(reg,ledger_path,decoded,first,second,*,confirmed=False,guard=lambda:None):
    require(confirmed is True,'Confirmacion explicita del resultado requerido')
    result=hex_valid(decoded['sha']);proof=find_verified(ledger_path,result)
    require(proof is not None,'No existe copia verificada con esta huella')
    p=proof['plan'];cid=p['career'];parent=p['checkpoint'];year=p['cycle_year']
    base=dict(schema=1,build=p['build'],game_date=p['date'],saves_loaded=p['loads'],players=p['baseline'])
    expected=apply_expected(population(base),p['changes'])
    # Full reader payload, not just the changed players. A new process may have a
    # lower load counter; the fresh CLI challenge binds both reads to one session.
    require(first['saves_loaded']==second['saves_loaded'] and first['game_date']==second['game_date']==p['date'] and population(first)==population(second)==expected,'Resultado activo distinto del plan completo')
    ref=compare(decoded,first,second)
    d,b,pop,n=snapshot_state(base)
    evidence=dict(schema=1,status='VERIFIED_COPY_LINKED_READ_ONLY',career=cid,cycle_year=year,checkpoint=parent,result_sha=result,plan_sha=p['plan_sha'],receipt_sha=native_digest(proof['receipt']),preflight_sha=proof['preflight_sha'],journal_sha=proof['journal_sha'],disk=proof['receipt']['disk'],matched=ref['matched'],undecoded=ref['undecoded'],user_declared=True,**FLAGS)
    raw=json.dumps(evidence,sort_keys=True,separators=(',',':'),ensure_ascii=False)
    require(not reg.in_transaction,'Transaccion ajena activa')
    with reg:
        reg.execute('BEGIN IMMEDIATE')
        chain=ancestors(reg,parent);ck=chain[0]
        require(all(x['career']==cid and x['provenance'] in ('explicit_new_root','explicit_descendant') for x in chain) and chain[-1]['provenance']=='explicit_new_root','Ascendencia de ensayo incompatible')
        require((ck['date'],ck['build'],ck['population'],ck['count'])==(d,b,pop,n),'Origen registrado no coincide con plan completo')
        require(reg.execute('SELECT enabled FROM career WHERE id=?',(cid,)).fetchone()[0]==1,'Carrera deshabilitada')
        reg.execute(LINK_SCHEMA)
        reg.execute('CREATE TABLE IF NOT EXISTS enrolled_reference(checkpoint TEXT PRIMARY KEY REFERENCES checkpoint(sha),reference_json TEXT NOT NULL,evidence_json TEXT NOT NULL)')
        old=reg.execute('SELECT * FROM checkpoint WHERE sha=?',(result,)).fetchone()
        attrs=(cid,parent,ref['date'],ref['build'],ref['population'],ref['count'])
        if old is not None:require(tuple(old[k] for k in ('career','parent','date','build','population','count'))==attrs and old['provenance']=='explicit_descendant','Resultado ya registrado con otra ascendencia')
        else:
            require(reg.execute('SELECT 1 FROM checkpoint WHERE parent=?',(parent,)).fetchone() is None,'Origen con otra rama registrada')
            require(reg.execute('SELECT 1 FROM checkpoint WHERE population=? AND date=? AND build=? AND count=?',(ref['population'],ref['date'],ref['build'],ref['count'])).fetchone() is None,'Poblacion de resultado ya registrada')
        prior=reg.execute('SELECT checkpoint,result_sha,plan_sha,evidence_json FROM verified_copy_link WHERE career=? AND cycle_year=?',(cid,year)).fetchone()
        if prior is not None:require(tuple(prior)==(parent,result,p['plan_sha'],raw) and old is not None,'Vinculo anual incompatible')
        else:
            require(reg.execute('SELECT 1 FROM checkpoint WHERE parent=? AND sha<>?',(parent,result)).fetchone() is None,'Rama competidora')
        # Re-read file/session/inventory at the commit boundary. The source ledger
        # is not modified, so interruption leaves either no link or an exact link.
        guard();require(find_verified(ledger_path,result)==proof,'Evidencia de copia cambiada')
        if old is None:
            reg.execute('INSERT INTO checkpoint VALUES(?,?,?,?,?,?,?,?,?)',(result,cid,parent,ref['date'],ref['build'],decoded.get('name','Resultado copia verificada'),'explicit_descendant',ref['population'],ref['count']))
            reg.execute('INSERT INTO enrolled_reference VALUES(?,?,?)',(result,json.dumps(dict(date=ref['date'],count=ref['count'],rows=ref['rows']),ensure_ascii=False),raw))
        else:
            require(reg.execute('SELECT 1 FROM enrolled_reference WHERE checkpoint=?',(result,)).fetchone() is not None,'Resultado sin referencia local')
        if prior is None:reg.execute('INSERT INTO verified_copy_link VALUES(?,?,?,?,?,?)',(cid,year,parent,result,p['plan_sha'],raw))
    return dict(evidence,already_linked=prior is not None)


def enroll_loaded(folder,save,ledger_path):
    """Use existing fresh read-only FM challenge, plus exact hash and explicit consent."""
    cfg=w.pf.read(folder/'menu_config.json');exe=Path(cfg['probe']).resolve();saves=Path(cfg['saves']).resolve();save=save.resolve()
    require(save.parent==saves and save.suffix.lower()=='.fm' and save.is_file(),'Selecciona resultado en games')
    require(w.sha_file(exe)[0]==w.pf.READER_SHA,'Lector incompatible')
    digest=w.sha_file(save)[0];proof=find_verified(ledger_path,digest);require(proof is not None,'Resultado no verificado')
    print('Resultado de copia verificado para carrera',proof['plan']['career'],'ciclo',proof['plan']['cycle_year'])
    print('Carga este archivo exacto, abre WDP y no avances. Solo se actualiza el registro local:',save)
    if input('Escribe VINCULAR COPIA para confirmar: ').strip()!='VINCULAR COPIA':return 0
    def challenge():
        ch=w.pf.read(folder/'menu_sesion.json');require(w.challenge_valid(ch,w.now()) and w.single_game(ch['pid']),'Sesion no disponible');return ch
    ch=challenge();key=w.session(ch)
    def live():
        require(w.session(challenge())==key and not (folder/'menu_preferencia.json').exists(),'Sesion o preferencia cambiada');p=w.probe(exe,ch['pid'])
        require(w.session(challenge())==key and p['saves_loaded']==ch['loads'],'Sesion cambiada');return p
    with closing(connect(folder/'carreras.sqlite3')) as reg:
        gate=w.match_registry(reg,saves,live)
        require(gate.get('status') in ('UNREGISTERED_POPULATION_CANDIDATE','REGISTERED_POPULATION_CANDIDATE') and len(gate.get('candidates',[]))==1 and gate['candidates'][0]['sha']==digest,'Resultado no identificado sin ambiguedad')
        first=live();decoded=decode(save);decoded['name']=save.name;second=live()
        require(decoded['sha']==digest,'Resultado cambiado')
        def guard():
            require(w.sha_file(save)[0]==digest and w.sha_file(exe)[0]==w.pf.READER_SHA and {h:[str(a) for a in paths] for h,paths in w.inventory(saves).items()}==gate['inventory'] and w.same(live(),second),'Sesion o archivos cambiados')
        report=register_verified(reg,ledger_path,decoded,first,second,confirmed=True,guard=guard)
    print(json.dumps(report,ensure_ascii=False,indent=2));return 0
