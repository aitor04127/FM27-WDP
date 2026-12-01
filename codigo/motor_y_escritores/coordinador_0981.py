"""Fail-closed coordinator for the already completed 0976 disposable trial.
No live FM inspection, subprocess, game writes, or production authorization.
The old batch entry point is stopped before compilation by the companion patch.
"""
import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
from registro_0980 import Ledger, load_evidence, require, ORIGINAL, RESULT, FLAGS

ROOT=Path(__file__).resolve().parent
EVIDENCE_DIR=ROOT/'evidencia'
DB=ROOT/'wdp_0981_ensayo.sqlite3'
SINGLE='fd885e44cfb9c4a6a3475da71819ff033690650888028fd5bbe388336fad86b7'
SINGLE_REPORT='34d0d2ec882d520ce35a65068895e4434d958095af53111fc4b378f78ed77fcb'
PREFLIGHT_REPORT='be296d5aa1188bae95404555533c533d493769d9312cef225a8e7a317f364c3b'
KNOWN={ORIGINAL:'KNOWN_ORIGINAL_CHECKPOINT',SINGLE:'KNOWN_SINGLE_TRIAL_RESULT',RESULT:'KNOWN_BATCH_TRIAL_RESULT'}

def sha_file(path):
    with Path(path).open('rb') as f:
        h=hashlib.sha256()
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()

def trusted_json(path,expected):
    raw=Path(path).read_bytes()
    require(hashlib.sha256(raw).hexdigest()==expected,'Evidencia modificada: '+Path(path).name)
    return json.loads(raw)

def evidence(folder=EVIDENCE_DIR):
    folder=Path(folder)
    p=folder/'escritura.json';q=folder/'recarga.json'
    b,receipt=load_evidence(p,q)
    s=trusted_json(folder/'individual.json',SINGLE_REPORT)
    require(s['status']=='PERSISTENCE_VERIFIED_DISPOSABLE_ONLY' and s['result_sha']==SINGLE and s['disk']['matched']==63516 and s['disk']['changed_uid']==14222108 and s['disk']['pa_before']==161 and s['disk']['pa_after']==162 and s['result_live_verified'] is True,'Evidencia individual distinta')
    f=trusted_json(folder/'preflight.json',PREFLIGHT_REPORT)
    require(f['status']=='DIRECT_FIELDS_MATCH_READ_ONLY' and f['checkpoint']==ORIGINAL and f['date']==20280621 and f['proposal']['targets']==208 and f['proposal']['evaluated']==3567 and f['native']['writes']==0,'Preflight distinto')
    require(all(x[k] is False for x in (s,f) for k in ('native_save_identity_verified','season_closure_verified')),'Flags inesperados')
    return b,receipt,p,q,f

def classify(path):
    if path is None:return dict(status='NO_FILE_SELECTED',sha256=None,loaded_identity_verified=False)
    p=Path(path);require(p.is_file() and p.suffix.lower()=='.fm','Se requiere un archivo .fm existente')
    before=p.stat();h=sha_file(p);after=p.stat()
    require((before.st_size,before.st_mtime_ns,before.st_ino)==(after.st_size,after.st_mtime_ns,after.st_ino),'Archivo modificado durante lectura')
    return dict(status=KNOWN.get(h,'UNKNOWN_CHECKPOINT'),sha256=h,loaded_identity_verified=False)

def assess(candidate=None,db=DB,folder=EVIDENCE_DIR):
    b,receipt,p,q,f=evidence(folder)
    file_status=classify(candidate)
    l=Ledger(db)
    try:
        record=l.record_verified(p,q)
        # Only the historical, exact batch is queried. It was seeded above with verified receipts.
        duplicate=l.reserve(b)
        require(duplicate['status']=='BLOCKED_ALREADY_VERIFIED' and duplicate['overlap']==184,'Registro no bloquea ensayo previo')
        altered=dict(b,checkpoint='a'*64,plan_sha='b'*64)
        overlap=l.reserve(altered)
        require(overlap['status']=='BLOCKED_OVERLAPPING_BATCH' and overlap['overlap']==184,'Registro no bloquea huella alternativa')
    finally:l.close()
    active=sum(c['targets'] for c in f['proposal']['by_competition'].values() if c['closure_evidence']=='round_robin_and_table')
    archive=sum(c['targets'] for c in f['proposal']['by_competition'].values() if c['closure_evidence']!='round_robin_and_table')
    require((active,archive)==(184,24),'Distribucion de cierre distinta')
    return dict(schema=1,tool='WDP 0.9.81 guarded historical batch entry',status='BLOCKED_ALREADY_VERIFIED_DISPOSABLE_ONLY',writer_started=False,compile_started=False,record=record['status'],duplicate=duplicate,alternate_checkpoint_overlap=overlap,file=file_status,season=2027,scope=b['scope'],closure=dict(official_verified=False,active_round_robin_and_table_targets=active,archive_unverified_targets=archive),reasons=['Ensayo historico ya verificado','Identidad nativa del guardado cargado no verificada','Cierre oficial no verificado','No se autoriza ninguna nueva escritura'],**FLAGS)

def stop_legacy_trial():
    """Called by the patched legacy Python entry point BEFORE compile or FM access."""
    return main([])

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--file',type=Path);args=ap.parse_args(argv)
    stamp=dt.datetime.now().strftime('%Y%m%d_%H%M%S_%f');out=ROOT/f'control_0981_{stamp}.json'
    try:report=assess(args.file)
    except (Exception,KeyboardInterrupt) as exc:
        report=dict(schema=1,tool='WDP 0.9.81 guarded historical batch entry',status='BLOCKED_GUARD_ERROR',writer_started=False,compile_started=False,error=str(exc)[:1500],**FLAGS)
    with out.open('x',encoding='utf-8') as f:json.dump(report,f,ensure_ascii=False,indent=2)
    print(report['status']);print('No se ejecuta escritor ni compilador. Informe: '+str(out))
    return 0 if report['status']=='BLOCKED_ALREADY_VERIFIED_DISPOSABLE_ONLY' else 1

if __name__=='__main__':raise SystemExit(main())
