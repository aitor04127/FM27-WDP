"""Resume only the observed held sports trial after WinError 123. No FM writes."""
import argparse
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing
from pathlib import Path
import beta_anual_nativa as b
import preflight_carrera as w
from beta_copia_girona import SPORTS_COPY_NAME, SPORTS_RESULT_NAME, compact, confirm, fresh_result, save_json
from registro_diario_nativo import check_preflight, classify_journal
from registro_0980 import canonical
from registro_copia_anual import CopyCycleLedger, lineage
from transaccion_anual import population, apply_expected
from persistencia_anual import disk_audit
from ensayo_pa_0973 import new_load


def require(ok, message):
    if not ok: raise ValueError(message)


def match_report(r, plan, dest):
    return (r.get('tool') == 'WDP native sports copy trial' and
            r.get('status') == 'HELD_PENDING_PERSISTENCE' and r.get('stage') == 'held' and
            r.get('writer_started') is True and type(r.get('game_writes')) is int and r['game_writes'] == len(plan['changes']) and
            r.get('plan_sha') == plan['plan_sha'] and r.get('checkpoint') == plan['checkpoint'] and
            r.get('copy') == str(dest) and 'WinError 123' in r.get('error', '') and
            r.get('ledger', {}).get('status') == 'HELD_PENDING_PERSISTENCE' and
            all(r.get(k) is False for k in ('write_authorized','permanent_write_authorized','native_save_identity_verified','production_eligible')))


def check_pending(db, plan, pre, rows):
    check_preflight(plan, pre)
    require(classify_journal(plan, rows) == 'HELD_PENDING_PERSISTENCE', 'Diario no confirma retencion')
    require(db.execute('PRAGMA quick_check').fetchall() == [('ok',)], 'SQLite danado')
    row = db.execute('SELECT plan,preflight,state,journal,result_sha,receipt FROM registered_copy_cycles WHERE plan_sha=?',(plan['plan_sha'],)).fetchone()
    require(row is not None and tuple(row) == (canonical(plan),canonical(pre),'HELD_PENDING_PERSISTENCE',canonical(rows),None,None), 'Reserva pendiente no coincide; no repetir')


def disk_read(path):
    # Isolate the same persistence decoder, not a weaker substitute.
    code = ('import json,sys; from pathlib import Path; import preflight_carrera as w; '
            'sys.path.insert(0,str(w.pf.ROOT/"dependencias"/"fmsave_01410")); '
            'from extraer_temporada import read_save; '
            'Path(sys.argv[2]).write_text(json.dumps(read_save(Path(sys.argv[1]),False),ensure_ascii=False),encoding="utf-8")')
    print('Auditando en disco:', path.name, flush=True)
    with tempfile.TemporaryDirectory() as d:
        out = Path(d)/'disk.json'
        subprocess.run([sys.executable,'-B','-c',code,str(path),str(out)],cwd=w.pf.ROOT,timeout=180,check=True)
        return w.pf.read(out)


def run(folder, root, temp, *, audited_result_sha=None):
    # Explicit recovery after the previous operator confirmation was cancelled.
    # A previous disk SHA is required; the disk is nevertheless audited again.
    resumed = audited_result_sha is not None
    if resumed:
        require(isinstance(audited_result_sha,str) and len(audited_result_sha)==64 and
                all(c in "0123456789abcdef" for c in audited_result_sha), "SHA auditado invalido")
    require(os.name == 'nt', 'Solo Windows')
    work=root/'ensayo_2028'; ledger_path=root/'registered_copy_cycles.sqlite3'
    require(ledger_path.is_file() and not ledger_path.is_symlink() and work.is_dir(), 'No existe reserva original')
    plan=b.check_sports_plan(w.pf.read(work/'plan.json')); pre=w.pf.read(work/'preflight.json')
    rows=[json.loads(line) for line in (work/'native.jsonl').read_text(encoding='utf-8-sig').splitlines()]
    cfg=w.pf.read(folder/'menu_config.json'); exe=Path(cfg['probe']).resolve(); saves=Path(cfg['saves']).resolve()
    base=saves/'GIRONA_TEST_MUNDIAL_v086.fm'; cur=saves/'GIRONA_TEST_2028v086.fm'; dest=saves/SPORTS_COPY_NAME
    hint=saves/SPORTS_RESULT_NAME
    reports=[]
    for path in temp.glob('WDP_deportiva_nativa_*/report.json'):
        r=w.pf.read(path)
        if match_report(r,plan,dest): reports.append(path)
    require(len(reports)==1,'No hay un unico informe del error de ruta tras escritura')
    require(not hint.is_symlink() and not dest.is_symlink() and not cur.is_symlink(), 'Ruta no autorizada')
    result=fresh_result(hint,saves,(base,cur,dest))
    require(result==hint and not dest.samefile(cur) and not dest.samefile(base), 'Alias o ruta no autorizada')
    h=w.sha_file(result)[0]
    require(h!=w.pf.CURRENT, 'Resultado identico al original')
    if resumed:
        require(h==audited_result_sha,'Resultado distinto del previamente auditado')
    def files_ok():
        require(w.sha_file(base)[0]==w.pf.BASE and w.sha_file(cur)[0]==w.pf.CURRENT and w.sha_file(dest)[0]==w.pf.CURRENT and w.sha_file(result)[0]==h and w.sha_file(exe)[0]==w.pf.READER_SHA, 'Archivos cambiados')
    def challenge():
        c=w.pf.read(folder/'menu_sesion.json')
        require(w.challenge_valid(c,w.now()) and w.single_game(c['pid']) and not (folder/'menu_preferencia.json').exists(),'Sesion no vigente o preferencia pendiente')
        return c
    def live(key):
        c=challenge(); require(w.session(c)==key,'Sesion cambiada')
        s=w.probe(exe,c['pid']); require(w.session(challenge())==key and s['saves_loaded']==c['loads'] and s['game_date']==plan['date'] and s['build']==plan['build'],'Lectura obsoleta')
        return s
    def ro(): return sqlite3.connect(ledger_path.resolve().as_uri()+'?mode=ro',uri=True)
    files_ok()
    with closing(ro()) as db: check_pending(db,plan,pre,rows)
    initial=dict(schema=1,build=plan['build'],game_date=plan['date'],saves_loaded=plan['loads'],players=plan['baseline'])
    want={u:(p['dateOfBirth'],p['currentAbility'],p['potentialAbility']) for u,p in apply_expected(population(initial),plan['changes']).items()}
    # In the explicit recovery mode only, allow exactly one prior load.
    # Never infer the loaded filename from the counter; a new witnessed load
    # of the fixed result is required in both modes.
    ch=challenge(); key=w.session(ch)
    expected_loads=plan['loads']+int(resumed)
    require(ch['loads']==expected_loads,
            'Contador no corresponde a una recarga previa exacta; conservar evidencias' if resumed else
            'La sesion ya no esta en la copia retenida; conservar evidencias')
    first=live(key); second=live(key)
    require(w.same(first,second) and compact(second)==want,'Poblacion retenida distinta')
    with closing(sqlite3.connect((folder/'carreras.sqlite3').resolve().as_uri()+'?mode=ro',uri=True)) as reg:
        lineage(reg,plan)
        a,z=disk_read(cur),disk_read(result)
        audit=disk_audit(plan,a,z); files_ok()
        require(compact(live(key))==want,'Poblacion retenida cambiada')
        print(json.dumps(dict(status='DISK_VERIFIED_ONLY',disk=audit,result_sha=h,
                              prior_reload_recovery=resumed,plan_loads=plan['loads'],observed_loads=key[2]),indent=2),flush=True)
        confirm('Carga mediante Cargar partida (NO Guardar como) exactamente:\n'+str(result)+
                '\nAbre WDP > Temporada. No guardes ni avances. Confirma solo cuando haya terminado la nueva carga.',
                'SI' if resumed else 'RESULTADO RECARGADO')
        after=w.session(challenge()); require(new_load(key,after),'No consta exactamente una recarga nueva')
        post1=live(after); post=live(after)
        require(w.same(post1,post) and compact(post)==want,'Poblacion de la recarga distinta')
        files_ok();lineage(reg,plan)
        with closing(ro()) as db: check_pending(db,plan,pre,rows)
        with closing(CopyCycleLedger(ledger_path)) as ledger:
            receipt=ledger.verify_copy(plan,rows,cur,result,post,readback_confirmed=True,reader=lambda path,full:a if path==cur else z)
            require(ledger.status(plan,reg)=='BLOCKED_CYCLE_ALREADY_VERIFIED','No se confirma bloqueo anual')
        files_ok();require(compact(live(after))==want,'Sesion posterior distinta; revisar recibo')
    return dict(status='SPORTS_COPY_PERSISTENCE_VERIFIED',stage='complete',source_report=str(reports[0]),prior_reload_recovery=resumed,plan_loads=plan['loads'],
                observed_loads_before=key[2],observed_loads_after=after[2],plan_sha=plan['plan_sha'],result_path=str(result),result_sha=h,disk=audit,verified_copy=receipt,duplicate_blocked=True,originals_unchanged=True,copy_unchanged=True,result_live_verified=True,game_writes=0,write_authorized=False,production_eligible=False)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--folder',type=Path,default=w.pf.PLUGIN)
    p.add_argument('--resume-after-reload',metavar='AUDITED_RESULT_SHA',
                   help='Recuperar tras una recarga previa exacta; SHA de la auditoria de disco anterior')
    args=p.parse_args()
    try:
        root=Path(os.environ['LOCALAPPDATA'])/'WDP'/'beta_deportiva_nativa'
        report=run(args.folder,root,Path(tempfile.gettempdir()),audited_result_sha=args.resume_after_reload)
        out=Path(tempfile.mkdtemp(prefix='WDP_deportiva_recuperada_'))/'report.json';save_json(out,report)
        print(json.dumps(report,indent=2), '\nInforme:',out,flush=True);return 0
    except (Exception,KeyboardInterrupt) as e:
        print('RECUPERACION BLOQUEADA:',e,'\nNo guardar, avanzar, borrar ni repetir el escritor.',flush=True);return 1

if __name__=='__main__':raise SystemExit(main())
