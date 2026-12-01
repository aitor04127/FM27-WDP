"""One disposable-copy PA +1 and restore test; no install, no persistent changes."""
import argparse, datetime as dt, json, os, shutil, subprocess, sys, time
from pathlib import Path
from preflight_0970 import (DEFAULT, PROBE_HASH, SAVES, BUILD, read, require, sha,
    plan, snapshot_index, digest, closed, check_journal)

ROOT=Path(__file__).resolve().parent
WRITER_HASH='92b43153d3be05ee07ad2587c6665ff104af2b8636ab7a383b3f59d4f10a2474'
COPY_NAME='WDP_ENSAYO_0973.fm'

def single_target(manifest,result):
    rows={r['uid']:r for r in result['annual']['rows']}
    candidates=[r for r in manifest['changes'] if r['new_pa']>r['pa'] and r['pa']<200 and rows[r['uid']]['source']=='active' and result['scope'][str(rows[r['uid']]['competition'])]['status']=='round_robin_and_table']
    require(bool(candidates),'Sin candidato activo para ensayo')
    r=min(candidates,key=lambda x:x['uid']); target=dict(r,new_pa=r['pa']+1)
    m=dict(manifest,changes=[target]);m.pop('plan_sha',None);m['plan_sha']=digest(m)
    return m,dict(target,name=rows[r['uid']]['name'],competition=rows[r['uid']]['competition'])

def new_load(before,after):
    # Menu.cs regenerates the nonce whenever the load/session tuple changes.
    return before[0]==after[0] and before[1]!=after[1] and type(after[2]) is int and after[2]==before[2]+1

def same_population(a,b):
    return a.get('game_date')==b.get('game_date')==20280621 and len(snapshot_index(a))==64327 and snapshot_index(a)==snapshot_index(b)

def check_restored(journal,m):
    records=[json.loads(line) for line in journal.read_text(encoding='utf-8-sig').splitlines()]
    require(len(records)==4,'Secuencia nativa incompleta o inesperada')
    p,s,i,r=records;t=m['changes'][0]
    require(p.get('status')=='PREFLIGHT_MATCH' and p.get('plan_sha')==m['plan_sha'] and p.get('players')==64327 and p.get('targets')==1 and p.get('writes')==0 and all(p.get(k) is False for k in ('native_save_identity_verified','season_closure_verified','permanent_write_authorized')),'Preflight nativo no confirmado')
    require(s.get('status')=='REVERSIBLE_TEST_STARTED' and i==dict(status='INTENT',uid=t['uid'],field='pa',old=t['pa'],new=t['new_pa']),'Intencion distinta')
    require(r.get('status')=='RESTORED_VERIFIED' and r.get('test_passed') is True and r.get('writes')==1 and r.get('players')==64327 and r.get('permanent_write_authorized') is False,'Restauracion no confirmada')
    return records

def copy_exclusive(src,dst,h):
    require(sha(src)==h,'Original distinto')
    with src.open('rb') as a,dst.open('xb') as b:shutil.copyfileobj(a,b);b.flush();os.fsync(b.fileno())
    require(sha(src)==sha(dst)==h,'Copia no coincide')

def ready_state(state,ch,t):
    if not isinstance(state,dict):return 'ESTADO_INVALIDO'
    if state.get('status')!='KNOWN_STATE_READ_ONLY':return str(state.get('status','ESTADO_SIN_STATUS'))
    if any(state.get(k)!=ch.get(k) for k in ('pid','nonce','loads')):return 'MENU_OTRA_SESION'
    age=state.get('observed_utc')
    if type(age) is not int or not 0<=t-age<=180:return 'MENU_NO_VIGENTE'
    if state.get('schema')!=1 or not closed(state) or state.get('ui_authorized') is not False:return 'FLAGS_INVALIDOS'
    if state.get('local_enabled') is not True:return 'PREVIA_DESACTIVADA'
    ev=state.get('evaluation')
    if not isinstance(ev,dict) or ev.get('status')!='PREVIEW_CACHED' or ev.get('motor')!='0.9.69' or ev.get('mode')!='exact_girona_experimental' or not closed(ev):return 'PREVIA_NO_LISTA'
    if (state.get('checkpoint'),state.get('date'),state.get('count'))!=(SAVES[2][1],20280621,64327):return 'GUARDADO_NO_ESPERADO'
    if ev.get('evaluated')!=3567 or ev.get('crosschecked')!=3567:return 'PREVIA_INCOMPLETA'
    return 'READY'

def wait_ready(challenge,read_state,session,clock,report,*,monotonic=time.monotonic,sleep=time.sleep,timeout=300):
    end=monotonic()+timeout;next_log=0;attempts=0
    while True:
        attempts+=1
        try:
            first=challenge();state=read_state();last=challenge()
            reason=ready_state(state,last,clock()) if session(first)==session(last) else 'SESION_CAMBIANTE'
            report['sync']={'attempts':attempts,'reason':reason,'menu_status':state.get('status') if isinstance(state,dict) else None,
                            'same_pid':isinstance(state,dict) and state.get('pid')==last.get('pid'),
                            'same_nonce':isinstance(state,dict) and state.get('nonce')==last.get('nonce'),
                            'same_loads':isinstance(state,dict) and state.get('loads')==last.get('loads')}
            if reason=='READY':return last,state
        except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError) as e:
            reason='LECTURA_O_SESION_NO_DISPONIBLE';report['sync']={'attempts':attempts,'reason':reason,'detail':str(e)[:250]}
        if monotonic()>=end:raise ValueError('No se sincronizo el menu: '+reason)
        if monotonic()>=next_log:
            print('Sincronizacion solo lectura: '+reason+'. Mantén FM en primer plano, en Temporada.',flush=True);next_log=monotonic()+15
        sleep(min(2,max(0,end-monotonic())))

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--game',type=Path);a=ap.parse_args()
    stamp=dt.datetime.now().strftime('%Y%m%d_%H%M%S_%f');out=ROOT/f'ensayo_0973_{stamp}.json';journal=ROOT/f'nativo_0973_{stamp}.jsonl';mp=ROOT/f'manifiesto_0973_{stamp}.json'
    report=dict(schema=1,tool='WDP 0.9.73 reversible PA test',status='BLOCKED_BEFORE_WRITE',permanent_write_authorized=False,native_save_identity_verified=False,season_closure_verified=False,writer_started=False)
    try:
        require(os.name=='nt','Solo Windows');writer=ROOT/'wdp-ensayo-0971.exe';require(writer.is_file() and sha(writer)==WRITER_HASH,'Ejecutable compilado 0971 ausente o SHA distinto. Extrae parche en carpeta 0971.')
        game=a.game or DEFAULT
        if not (game/'fm.exe').is_file():game=Path(input('Ruta de instalacion FM27 (sin comillas): ').strip().strip('"'))
        folder=game/'BepInEx'/'plugins'/'FM27WDPMenu';cfg=read(folder/'menu_config.json');exe=Path(cfg['probe']).resolve();saves=Path(cfg['saves']);require(exe.name.lower()=='fmlibre-probe.exe' and exe.is_file() and sha(exe)==PROBE_HASH,'Lector estable no coincide')
        sys.path.append(str(folder))
        from menu_core import challenge_valid,session,single_game,now
        from automatizacion import probe
        from integrado_0969 import evaluate_pair
        base,current=[saves/SAVES[i][0] for i in (0,2)]
        # Unique disposable directory outside save watcher, easy to browse via Load Game.
        dest=ROOT/COPY_NAME; require(not dest.exists(),'Ya existe la copia de ensayo; no se sobrescribe')
        def files_ok(copy=False):
            require(sha(base)==SAVES[0][1] and sha(current)==SAVES[2][1] and sha(exe)==PROBE_HASH and sha(writer)==WRITER_HASH,'Originales o ejecutables modificados')
            if copy:require(sha(dest)==SAVES[2][1],'Copia modificada')
        def challenge():
            c=read(folder/'menu_sesion.json');require(challenge_valid(c,now()) and single_game(c['pid']),'Sesion no disponible');require(not (folder/'menu_preferencia.json').exists(),'Preferencia pendiente');return c
        print('Esperando previa vigente de WDP. Vuelve a FM27, abre Temporada y mantenlo en primer plano hasta que el CMD solicite la copia.',flush=True)
        initial,state=wait_ready(challenge,lambda:read(folder/'menu_estado.json'),session,now,report);pid=initial['pid'];session0=session(initial)
        def guard(expected):require(session(challenge())==expected,'Sesion modificada durante comprobacion')
        files_ok();guard(session0)
        print('Recalculando y contrastando la previa original, solo lectura...',flush=True)
        result=evaluate_pair(base,current);guard(session0);first=probe(exe,pid);guard(session0);files_ok()
        full,summary=plan(result,state,first);require(summary['targets']==208 and summary['evaluated']==3567,'Previa distinta a la comprobada')
        m,target=single_target(full,result);report['target']=target
        copy_exclusive(current,dest,SAVES[2][1]);report['copy']=str(dest);files_ok(True)
        print('\nCOPIA DESECHABLE CREADA:\n'+str(dest),flush=True)
        print('En FM27, CARGAR PARTIDA (no Guardar como), busca esta ruta y abre SOLO esa copia.\nNo avances, no guardes y deja FM abierto. Regresa a esta ventana.',flush=True)
        require(input('Escribe exactamente COPIA CARGADA para confirmar: ').strip()=='COPIA CARGADA','Confirmacion cancelada')
        second=challenge();s2=session(second);require(new_load(session0,s2),'No consta exactamente una recarga en el mismo proceso')
        live=probe(exe,pid);guard(s2);files_ok(True)
        require(live['saves_loaded']==second['loads'] and same_population(first,live),'La poblacion de la copia no coincide con la original')
        m['loads']=live['saves_loaded'];m['baseline']=sorted(snapshot_index(live).values(),key=lambda x:x['uid']);m.pop('plan_sha',None);m['plan_sha']=digest(m)
        # Reuse the installed read-only native command, then independently compare again.
        with mp.open('x',encoding='utf-8') as f:json.dump(m,f,ensure_ascii=False,separators=(',',':'))
        pre=ROOT/f'previo_0973_{stamp}.jsonl';guard(s2);files_ok(True)
        r=subprocess.run([str(exe),'--pid',str(pid),'wdp-preflight','--input',str(mp),'--journal',str(pre)],capture_output=True,encoding='utf-8',errors='replace',timeout=300)
        require(r.returncode==0 and pre.is_file(),'Preflight de la copia fallo');report['preflight']=check_journal(pre,m)
        guard(s2);files_ok(True)
        print(f"\nObjetivo: {target['name']} UID {target['uid']} | CA {target['ca']} intacto | PA {target['pa']} -> {target['new_pa']} -> {target['pa']}",flush=True)
        require(input('Solo en la copia desechable OFFLINE. Escribe ENSAYAR PA para realizar y restaurar el cambio: ').strip()=='ENSAYAR PA','Ensayo cancelado')
        guard(s2);files_ok(True);require(digest({k:v for k,v in read(mp).items() if k!='plan_sha'})==m['plan_sha'],'Manifiesto cambiado')
        report['writer_started']=True;report['status']='RESTORE_UNCONFIRMED_DO_NOT_SAVE'
        # No timeout: never terminate a writer during rollback.
        r=subprocess.run([str(writer),'--pid',str(pid),'wdp-reversible','--input',str(mp),'--journal',str(journal),'--confirm-backup'],capture_output=True,encoding='utf-8',errors='replace')
        report.update(native_exit=r.returncode,native_output=(r.stdout+'\n'+r.stderr)[-3000:]);require(r.returncode==0 and journal.is_file(),'Escritor fallo o registro ausente')
        report['native']=check_restored(journal,m);guard(s2);last=probe(exe,pid);guard(s2);files_ok(True)
        require(last['saves_loaded']==live['saves_loaded'] and same_population(live,last),'Lectura independiente posterior distinta')
        report.update(status='REVERSIBLE_PA_RESTORED_VERIFIED',population=64327,net_pa_change=0,original_save_unchanged=True,copy_unchanged=True)
    except (Exception,KeyboardInterrupt) as e:
        report['error']=str(e)[:1500]
        if journal.is_file():report['journal_tail']=journal.read_text(encoding='utf-8',errors='replace')[-6000:]
    finally:
        with out.open('x',encoding='utf-8') as f:json.dump(report,f,ensure_ascii=False,indent=2)
        print('\n'+report['status']+'\nInforme: '+str(out),flush=True)
        print('NO GUARDES LA PARTIDA DE ENSAYO. Si el escritor se inicio, cierra FM sin guardar y vuelve a cargar el original.',flush=True)
    return 0 if report['status']=='REVERSIBLE_PA_RESTORED_VERIFIED' else 1
if __name__=='__main__':raise SystemExit(main())
