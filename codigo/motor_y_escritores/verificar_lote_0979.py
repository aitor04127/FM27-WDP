"""Resume the verified 0976 disposable batch on disk. No game writes."""
import argparse, datetime as dt, json, os, sys
from pathlib import Path
from preflight_0970 import DEFAULT, PROBE_HASH, SAVES, read, require, sha, digest
from lote_pa_0976 import compact, expected_after, check_disk, check_held
from verificar_persistencia_0975 import validate_manifest as validate_single, STAMP as SINGLE_STAMP
from extraer_temporada import read_save
from ensayo_pa_0973 import new_load
ROOT=Path(__file__).resolve().parent
STAMP='20261201_153011_147004'
RESULT_HASH='3678576bcad57755a8442948ef67d3f8676dcc50c9c88215e2042f17e05400a2'
PLAN_HASH='4fd483eacb823b2edb4fe0ec91afb8c4b61b600cd89eb405675eb9afa220e451'

def validate_batch(m):
    require(m.get('plan_sha')==PLAN_HASH and digest({k:v for k,v in m.items() if k!='plan_sha'})==PLAN_HASH,'Manifiesto 0976 distinto')
    require(all(m.get(k) is False for k in ('write_authorized','native_save_identity_verified','season_closure_verified')),'Flags de ensayo distintos')
    ts=m['changes'];require(len(ts)==184 and len({t['uid'] for t in ts})==184,'Objetivos distintos')
    d=[t['new_pa']-t['pa'] for t in ts];require(sum(x>0 for x in d)==144 and sum(x<0 for x in d)==40 and sum(d)==363,'Distribucion distinta')
    before=compact({'schema':m['schema'],'build':m['build'],'game_date':m['date'],'saves_loaded':m['loads'],'players':m['baseline']})
    return before,expected_after(before,ts)

def check_result_path(p,protected):
    p=p.resolve();require(p.is_file() and p.suffix.lower()=='.fm','Archivo .fm no localizado');require(p not in {x.resolve() for x in protected},'No selecciones original ni copia inicial');require(sha(p)==RESULT_HASH,'El archivo no coincide con los bytes verificados de los 184 cambios');return p

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--game',type=Path);ap.add_argument('--result',type=Path);a=ap.parse_args()
    stamp=dt.datetime.now().strftime('%Y%m%d_%H%M%S_%f');out=ROOT/f'verificacion_lote_0979_{stamp}.json'
    report=dict(schema=1,tool='WDP 0.9.79 batch resume read-only',status='BLOCKED',game_writes=0,permanent_write_authorized=False,native_save_identity_verified=False,season_closure_verified=False)
    try:
        require(os.name=='nt','Solo Windows');work=ROOT/f'WDP_LOTE_{STAMP}';m=read(work/'manifest.json');before,after=validate_batch(m);check_held(work/'native.jsonl',m)
        require(before==validate_single(read(ROOT/f'WDP_PERSISTENCIA_{SINGLE_STAMP}'/'manifest.json')),'Poblacion original no coincide con ensayo 0975')
        game=a.game or DEFAULT
        if not (game/'fm.exe').is_file():game=Path(input('Ruta de instalacion FM27: ').strip().strip('"'))
        folder=game/'BepInEx'/'plugins'/'FM27WDPMenu';cfg=read(folder/'menu_config.json');exe=Path(cfg['probe']).resolve();original=Path(cfg['saves'])/SAVES[2][0];base=Path(cfg['saves'])/SAVES[0][0];initial=work/'WDP_ORIGEN_0976.fm';protected=(original,base,initial)
        result=a.result
        if result is None:
            print('Arrastra al CMD el archivo .fm de los 184 cambios que enviaste a ChatGPT (WDP_ORIGEN_0976_2026120.fm). El nombre puede variar; se comprueba su SHA256.',flush=True)
            result=Path(input('Ruta del resultado: ').strip().strip('"'))
        result=check_result_path(result,protected)
        def files_ok():
            require(sha(original)==SAVES[2][1] and sha(initial)==SAVES[2][1] and sha(base)==SAVES[0][1],'Originales o copia inicial distintos');check_result_path(result,protected)
            require(exe.name.lower()=='fmlibre-probe.exe' and sha(exe)==PROBE_HASH,'Lector estable distinto')
        files_ok();report.update(result_path=str(result),result_sha=RESULT_HASH,plan_sha=PLAN_HASH,target_count=184)
        report['disk']=check_disk(read_save(original,False),read_save(result,False),m['changes']);files_ok();report['status']='DISK_VERIFIED_ONLY'
        print('DISCO VERIFICADO. No se ha escrito nada. Ahora carga el ORIGINAL SIN GUARDAR:\n'+str(original),flush=True)
        sys.path.append(str(folder))
        from menu_core import challenge_valid,session,single_game,now
        from automatizacion import probe
        def challenge():
            c=read(folder/'menu_sesion.json');require(challenge_valid(c,now()) and single_game(c['pid']),'Sesion no disponible');require(not (folder/'menu_preferencia.json').exists(),'Preferencia pendiente');return c
        require(input('Tras cargar el original escribe ORIGINAL RECARGADO: ').strip()=='ORIGINAL RECARGADO','Confirmacion cancelada')
        c=challenge();s=session(c);p=probe(exe,c['pid']);require(session(challenge())==s and p['saves_loaded']==c['loads'] and compact(p)==before,'Original en memoria distinto');files_ok();report['original_live_verified']=True
        print('Original verificado. CARGA el RESULTADO SIN GUARDAR:\n'+str(result),flush=True)
        require(input('Tras cargar el resultado escribe RESULTADO RECARGADO: ').strip()=='RESULTADO RECARGADO','Confirmacion cancelada')
        c2=challenge();s2=session(c2);require(new_load(s,s2),'No consta exactamente una recarga del resultado');p2=probe(exe,c2['pid']);require(session(challenge())==s2 and p2['saves_loaded']==c2['loads'] and compact(p2)==after,'Resultado en memoria distinto');files_ok()
        report.update(status='BATCH_PERSISTENCE_VERIFIED_DISPOSABLE_ONLY',population=64327,net_pa_change=363,up=144,down=40,original_save_unchanged=True,initial_copy_unchanged=True,result_live_verified=True)
    except (Exception,KeyboardInterrupt) as e:report['error']=str(e)[:1500]
    finally:
        with out.open('x',encoding='utf-8') as f:json.dump(report,f,ensure_ascii=False,indent=2)
        print('\n'+report['status']+'\nInforme: '+str(out)+'\nNo guardes ni avances. Carga el original sin guardar.',flush=True)
    return 0 if report['status']=='BATCH_PERSISTENCE_VERIFIED_DISPOSABLE_ONLY' else 1
if __name__=='__main__':raise SystemExit(main())
