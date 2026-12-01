"""Disposable, single-player PA persistence trial. No automatic application."""
import argparse, datetime as dt, json, os, shutil, subprocess, sys
from pathlib import Path
from preflight_0970 import DEFAULT, PROBE_HASH, SAVES, read, require, sha, plan, snapshot_index, digest, check_journal
from ensayo_pa_0973 import wait_ready, new_load, same_population, single_target, copy_exclusive, WRITER_HASH
from extraer_temporada import read_save, unique
from preparar_escritor_0971 import find_cargo
ROOT=Path(__file__).resolve().parent
TARGET=dict(uid=14222108,birth=20030415,ca=154,pa=161,new_ca=154,new_pa=162)
ORIGINAL_SOURCES={'main.rs':'a49358e2ea003f2a15e069b5f3eda78d1be7fd88ce2192f3f44b47dc864ec512','wdp_generic.rs':'7f511b7090f9bd83274991e320045eb9e4aac36b9f556d0055ccd4732e5f9a9a'}
PATCH_SOURCES={'wdp_generic_0974.rs': 'aaad342d62d9a95a7ceacddf9843b0c42f89a6467f9ef3f27e640b5394f891c5', 'main_0974.rs': 'f84650308b0f2545f8fa7d33ec8d7724f26f19bf23f96ba22a70f26a43123016'}

def compact(s):
    require(s.get('game_date')==20280621,'Fecha nativa distinta')
    by=snapshot_index(s);require(len(by)==64327,'Poblacion nativa distinta')
    return {u:(p.get('dateOfBirth'),p['currentAbility'],p['potentialAbility']) for u,p in by.items()}

def expected_after(before):
    out=dict(before);u=TARGET['uid'];require(u in out,'Objetivo ausente')
    birth,c,p=out[u];require((birth,c,p)==({'year':2003,'month':4,'day':15},154,161),'Objetivo distinto')
    out[u]=(birth,154,162);return out

def check_disk(a,b):
    require(a['game_date']==b['game_date']=='2028-06-21' and a['build']==b['build'],'Fecha/build del guardado distinto')
    x,y=unique(a['players']),unique(b['players']);require(x.keys()==y.keys(),'Poblacion decodificada del guardado distinta')
    u=TARGET['uid'];require(u in x and (x[u]['birth'],x[u]['ca'],x[u]['pa'])==('2003-04-15',154,161),'Objetivo original de disco distinto')
    diffs=[i for i in x if (x[i]['birth'],x[i]['ca'],x[i]['pa'])!=(y[i]['birth'],y[i]['ca'],y[i]['pa'])]
    require(diffs==[u] and (y[u]['birth'],y[u]['ca'],y[u]['pa'])==('2003-04-15',154,162),'Diferencias de disco inesperadas')
    return {'matched':len(x),'changed_uid':u,'ca':154,'pa_before':161,'pa_after':162,'warnings_before':a.get('warnings',{}),'warnings_after':b.get('warnings',{})}

def check_held(path,m):
    rs=[json.loads(line) for line in path.read_text(encoding='utf-8-sig').splitlines()];require(len(rs)==4,'Registro nativo incompleto')
    p,s,i,r=rs;require(p.get('status')=='PREFLIGHT_MATCH' and p.get('plan_sha')==m['plan_sha'] and p.get('players')==64327 and p.get('targets')==1 and p.get('writes')==0 and all(p.get(k) is False for k in ('native_save_identity_verified','season_closure_verified','permanent_write_authorized')),'Preflight distinto')
    require(s.get('status')=='PERSISTENCE_TRIAL_STARTED' and i==dict(status='INTENT',uid=14222108,field='pa',old=161,new=162),'Intencion distinta')
    require(r==dict(status='PERSISTENCE_TRIAL_HELD_VERIFIED',writes=1,players=64327,permanent_write_authorized=False),'Retencion no verificada');return rs

def compile_trial(work):
    src=ROOT/'native_source';rel=Path('crates/fmlibre-probe/src');cargo=find_cargo();require(cargo,'Cargo no disponible')
    for name,h in ORIGINAL_SOURCES.items():require(sha(src/rel/name)==h,'Fuente 0971 distinta: '+name)
    for name,h in PATCH_SOURCES.items():require(sha(ROOT/name)==h,'Parche de fuente distinto: '+name)
    dst=work/'native_source';shutil.copytree(src,dst,ignore=shutil.ignore_patterns('target','.git'))
    for name in ORIGINAL_SOURCES:shutil.copyfile(ROOT/(Path(name).stem+'_0974.rs'),dst/rel/name)
    env=dict(os.environ,CARGO_TARGET_DIR=str(ROOT/'build_0974'));log=work/'compilacion.log'
    with log.open('x',encoding='utf-8') as f:
        for args in (['test','--locked','-p','fmlibre-probe','wdp_generic::tests::pa_only_gate','--','--exact'],['build','--locked','--release','-p','fmlibre-probe']):
            print('Cargo '+' '.join(args),flush=True);f.write('> cargo '+' '.join(args)+'\n');f.flush()
            r=subprocess.run([cargo,*args],cwd=dst,env=env,stdout=f,stderr=subprocess.STDOUT);f.flush();require(r.returncode==0,'Compilacion fallo: '+str(log))
            if args[0]=='test':
                t=log.read_text(encoding='utf-8',errors='replace');require('pa_only_gate ... ok' in t and '1 passed; 0 failed' in t,'Prueba nativa no confirmada')
    binary=ROOT/'build_0974'/'release'/'fmlibre-probe.exe';require(binary.is_file(),'No se genero escritor')
    writer=work/'wdp-persistencia-0974.exe';shutil.copyfile(binary,writer);return writer,sha(writer)

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--game',type=Path);args=ap.parse_args()
    stamp=dt.datetime.now().strftime('%Y%m%d_%H%M%S_%f');out=ROOT/f'persistencia_0974_{stamp}.json';work=ROOT/f'WDP_PERSISTENCIA_{stamp}'
    report=dict(schema=1,tool='WDP 0.9.74 disposable persistence trial',status='BLOCKED_BEFORE_WRITE',writer_started=False,permanent_write_authorized=False,native_save_identity_verified=False,season_closure_verified=False)
    try:
        require(os.name=='nt','Solo Windows');require(sha(ROOT/'wdp-ensayo-0971.exe')==WRITER_HASH,'Escritor reversible original distinto')
        work.mkdir();print('Compilando escritor separado. No accede a FM durante compilacion.',flush=True);writer,wh=compile_trial(work);report['writer_sha']=wh;report['compile_ok']=True
        game=args.game or DEFAULT
        if not (game/'fm.exe').is_file():game=Path(input('Ruta de instalacion FM27: ').strip().strip('"'))
        folder=game/'BepInEx'/'plugins'/'FM27WDPMenu';cfg=read(folder/'menu_config.json');exe=Path(cfg['probe']).resolve();saves=Path(cfg['saves']);require(exe.name.lower()=='fmlibre-probe.exe' and sha(exe)==PROBE_HASH,'Lector estable distinto')
        sys.path.append(str(folder))
        from menu_core import challenge_valid,session,single_game,now
        from automatizacion import probe
        from integrado_0969 import evaluate_pair
        base,current=[saves/SAVES[i][0] for i in (0,2)]
        dest=work/'WDP_ORIGEN_0974.fm';saved=work/'WDP_RESULTADO_0974.fm';mp=work/'manifest.json';journal=work/'native.jsonl'
        def files_ok(copy=False):
            require(sha(base)==SAVES[0][1] and sha(current)==SAVES[2][1] and sha(exe)==PROBE_HASH and sha(writer)==wh and sha(ROOT/'wdp-ensayo-0971.exe')==WRITER_HASH,'Originales o ejecutables modificados')
            if copy:require(sha(dest)==SAVES[2][1],'Copia inicial modificada')
        def challenge():
            c=read(folder/'menu_sesion.json');require(challenge_valid(c,now()) and single_game(c['pid']),'Sesion no disponible');require(not (folder/'menu_preferencia.json').exists(),'Preferencia pendiente');return c
        def guard(expected):require(session(challenge())==expected,'Sesion modificada durante comprobacion')
        print('Carga el ORIGINAL GIRONA_TEST_2028v086.fm y abre Temporada de WDP. No avances.',flush=True)
        initial,state=wait_ready(challenge,lambda:read(folder/'menu_estado.json'),session,now,report);pid=initial['pid'];s0=session(initial)
        require(input('Confirma que esta cargado el ORIGINAL: escribe ORIGINAL CARGADO: ').strip()=='ORIGINAL CARGADO','Confirmacion cancelada')
        files_ok();guard(s0);result=evaluate_pair(base,current);guard(s0);first=probe(exe,pid);guard(s0);files_ok()
        full,summary=plan(result,state,first);require(summary['targets']==208 and summary['evaluated']==3567,'Previa distinta');m,target=single_target(full,result);require(m['changes']==[TARGET],'Objetivo no coincide con ensayo previo');report['target']=target
        before=compact(first);after=expected_after(before);copy_exclusive(current,dest,SAVES[2][1]);files_ok(True);report['copy']=str(dest);report['result_path']=str(saved)
        print('\nCARGAR PARTIDA (NO guardar como):\n'+str(dest)+'\nSolo esta copia desechable OFFLINE. No avances ni guardes.',flush=True)
        require(input('Escribe COPIA CARGADA: ').strip()=='COPIA CARGADA','Confirmacion cancelada');s2=session(challenge());require(new_load(s0,s2),'No consta exactamente una recarga');live=probe(exe,pid);guard(s2);files_ok(True);require(same_population(first,live),'Poblacion de la copia distinta')
        m['loads']=live['saves_loaded'];m['baseline']=sorted(snapshot_index(live).values(),key=lambda x:x['uid']);m.pop('plan_sha',None);m['plan_sha']=digest(m)
        with mp.open('x',encoding='utf-8') as f:json.dump(m,f,ensure_ascii=False,separators=(',',':'))
        pre=work/'preflight.jsonl';r=subprocess.run([str(exe),'--pid',str(pid),'wdp-preflight','--input',str(mp),'--journal',str(pre)],capture_output=True,encoding='utf-8',errors='replace',timeout=300);require(r.returncode==0 and pre.is_file(),'Preflight fallo');report['preflight']=check_journal(pre,m)
        print('Matias Soule: CA 154 intacto; PA 161 -> 162. Esta vez se retiene hasta Guardar como en un TERCER archivo.',flush=True)
        require(input('Solo en la copia: escribe PROBAR PERSISTENCIA: ').strip()=='PROBAR PERSISTENCIA','Ensayo cancelado');guard(s2);files_ok(True);require(not saved.exists() and digest({k:v for k,v in read(mp).items() if k!='plan_sha'})==m['plan_sha'],'Resultado ya existe o manifiesto distinto')
        report['writer_started']=True;report['status']='DO_NOT_SAVE_UNVERIFIED'
        r=subprocess.run([str(writer),'--pid',str(pid),'wdp-persistence-trial','--input',str(mp),'--journal',str(journal),'--confirm-backup'],capture_output=True,encoding='utf-8',errors='replace');report.update(native_exit=r.returncode,native_output=(r.stdout+'\n'+r.stderr)[-3000:]);require(r.returncode==0 and journal.is_file(),'Escritor fallo');report['native']=check_held(journal,m);guard(s2);files_ok(True);require(compact(probe(exe,pid))==after,'Lectura posterior distinta');guard(s2)
        report['status']='COPY_PA_HELD_SAVE_NOT_VERIFIED'
        print('\nPA 162 confirmado. En FM usa GUARDAR COMO y guarda SOLO con este nombre y ruta:\n'+str(saved)+'\nNo sobrescribas ningun archivo. No avances de fecha.',flush=True)
        require(input('Tras acabar el guardado escribe RESULTADO GUARDADO: ').strip()=='RESULTADO GUARDADO','Confirmacion cancelada');files_ok(True);require(saved.is_file(),'Resultado no localizado en ruta exacta');guard(s2)
        old_disk=read_save(current,False);new_disk=read_save(saved,False);report['disk']=check_disk(old_disk,new_disk);result_hash=sha(saved);require(result_hash==new_disk['sha'] and result_hash!=SAVES[2][1],'Resultado de disco distinto o sin cambios');report['result_sha']=result_hash;files_ok(True)
        print('\nDisco verificado. CARGA el ORIGINAL (no guardes la copia):\n'+str(current),flush=True)
        require(input('Escribe ORIGINAL RECARGADO: ').strip()=='ORIGINAL RECARGADO','Confirmacion cancelada');s3=session(challenge());require(new_load(s2,s3),'No consta recarga del original');require(compact(probe(exe,pid))==before,'Original en memoria distinto');guard(s3);files_ok(True)
        print('\nAhora CARGA el RESULTADO:\n'+str(saved)+'\nNo avances ni guardes.',flush=True)
        require(input('Escribe RESULTADO RECARGADO: ').strip()=='RESULTADO RECARGADO','Confirmacion cancelada');s4=session(challenge());require(new_load(s3,s4),'No consta recarga del resultado');require(compact(probe(exe,pid))==after,'Resultado recargado distinto');guard(s4);files_ok(True);require(sha(saved)==result_hash,'Resultado modificado durante verificacion')
        report.update(status='PERSISTENCE_VERIFIED_DISPOSABLE_ONLY',population=64327,net_pa_change=1,original_save_unchanged=True,initial_copy_unchanged=True,permanent_write_authorized=False)
    except (Exception,KeyboardInterrupt) as e:report['error']=str(e)[:1500]
    finally:
        with out.open('x',encoding='utf-8') as f:json.dump(report,f,ensure_ascii=False,indent=2)
        print('\n'+report['status']+'\nInforme: '+str(out),flush=True)
        print('No guardes ni avances. Vuelve a cargar el original sin guardar; conserva los archivos de ensayo y el informe.',flush=True)
    return 0 if report['status']=='PERSISTENCE_VERIFIED_DISPOSABLE_ONLY' else 1
if __name__=='__main__':raise SystemExit(main())
