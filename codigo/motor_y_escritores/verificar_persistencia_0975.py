"""Resume 0974 after the result was saved to another folder. Read-only game access."""
import argparse, datetime as dt, json, os, sys
from pathlib import Path
from preflight_0970 import DEFAULT, PROBE_HASH, SAVES, read, require, sha, digest
from persistencia_0974 import TARGET, compact, expected_after, check_disk
from extraer_temporada import read_save
from ensayo_pa_0973 import new_load
ROOT=Path(__file__).resolve().parent
STAMP='20261201_133126_227805'
RESULT_HASH='fd885e44cfb9c4a6a3475da71819ff033690650888028fd5bbe388336fad86b7'
PLAN_HASH='7e08567e26cb9a18749786a3761cacf1188b637b05e872c4a1b48138bc0e00ca'

def validate_manifest(m):
    require(m.get('plan_sha')==PLAN_HASH and digest({k:v for k,v in m.items() if k!='plan_sha'})==PLAN_HASH,'Manifiesto original distinto')
    require(m.get('changes')==[TARGET] and all(m.get(k) is False for k in ('write_authorized','native_save_identity_verified','season_closure_verified')),'Objetivo o flags distintos')
    return compact({'schema':m['schema'],'build':m['build'],'game_date':m['date'],'saves_loaded':m['loads'],'players':m['baseline']})

def check_result_path(p):
    require(p.is_file() and p.suffix.lower()=='.fm','Archivo .fm no localizado')
    require(sha(p)==RESULT_HASH,'El archivo no coincide con el resultado enviado y verificado')

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--game',type=Path);ap.add_argument('--result',type=Path);a=ap.parse_args()
    stamp=dt.datetime.now().strftime('%Y%m%d_%H%M%S_%f');out=ROOT/f'verificacion_0975_{stamp}.json'
    report=dict(schema=1,tool='WDP 0.9.75 resume persistence read-only',status='BLOCKED',game_writes=0,permanent_write_authorized=False,native_save_identity_verified=False,season_closure_verified=False)
    try:
        require(os.name=='nt','Solo Windows');work=ROOT/f'WDP_PERSISTENCIA_{STAMP}';mp=work/'manifest.json'
        before=validate_manifest(read(mp));after=expected_after(before)
        game=a.game or DEFAULT
        if not (game/'fm.exe').is_file():game=Path(input('Ruta de instalacion FM27: ').strip().strip('"'))
        folder=game/'BepInEx'/'plugins'/'FM27WDPMenu';cfg=read(folder/'menu_config.json');exe=Path(cfg['probe']).resolve();original=Path(cfg['saves'])/SAVES[2][0]
        result=a.result
        if result is None:
            print('Arrastra al CMD el archivo WDP_RESULTADO_0974.fm que enviaste a ChatGPT y pulsa Enter.',flush=True)
            result=Path(input('Ruta del resultado: ').strip().strip('"'))
        result=result.resolve();require(result!=original.resolve(),'No selecciones el original')
        def files_ok():
            require(sha(original)==SAVES[2][1] and sha(work/'WDP_ORIGEN_0974.fm')==SAVES[2][1],'Original o copia inicial distintos');check_result_path(result)
            require(exe.name.lower()=='fmlibre-probe.exe' and sha(exe)==PROBE_HASH,'Lector estable distinto')
        files_ok();report['result_path']=str(result);report['result_sha']=RESULT_HASH
        report['disk']=check_disk(read_save(original,False),read_save(result,False));files_ok();report['status']='DISK_VERIFIED_ONLY'
        print('DISCO VERIFICADO. No se ha escrito nada. Ahora carga el ORIGINAL SIN GUARDAR:\n'+str(original),flush=True)
        sys.path.append(str(folder))
        from menu_core import challenge_valid,session,single_game,now
        from automatizacion import probe
        def challenge():
            c=read(folder/'menu_sesion.json');require(challenge_valid(c,now()) and single_game(c['pid']),'Sesion no disponible');return c
        require(input('Tras cargar el original escribe ORIGINAL RECARGADO: ').strip()=='ORIGINAL RECARGADO','Confirmacion cancelada')
        c=challenge();s=session(c);p=probe(exe,c['pid']);require(session(challenge())==s and p['saves_loaded']==c['loads'] and compact(p)==before,'Original en memoria distinto');files_ok();report['original_live_verified']=True
        print('Original verificado. CARGA el RESULTADO SIN GUARDAR:\n'+str(result),flush=True)
        require(input('Tras cargar el resultado escribe RESULTADO RECARGADO: ').strip()=='RESULTADO RECARGADO','Confirmacion cancelada')
        c2=challenge();s2=session(c2);require(new_load(s,s2),'No consta exactamente una recarga del resultado');p2=probe(exe,c2['pid']);require(session(challenge())==s2 and p2['saves_loaded']==c2['loads'] and compact(p2)==after,'Resultado en memoria distinto');files_ok()
        report.update(status='PERSISTENCE_VERIFIED_DISPOSABLE_ONLY',population=64327,net_pa_change=1,original_save_unchanged=True,initial_copy_unchanged=True,result_live_verified=True)
    except (Exception,KeyboardInterrupt) as e:report['error']=str(e)[:1500]
    finally:
        with out.open('x',encoding='utf-8') as f:json.dump(report,f,ensure_ascii=False,indent=2)
        print('\n'+report['status']+'\nInforme: '+str(out)+'\nNo guardes ni avances. Carga el original sin guardar.',flush=True)
    return 0 if report['status']=='PERSISTENCE_VERIFIED_DISPOSABLE_ONLY' else 1
if __name__=='__main__':raise SystemExit(main())
