"""Build and stage the candidate read-only UI OUTSIDE FM. No installation or writes to saves."""
import argparse,hashlib,json,os,shutil,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
MENU=ROOT/'codigo/menu_0982';ENGINE=ROOT/'codigo/motor_y_escritores';CS=ROOT/'codigo/menu_1_0'
DEFAULT=Path(r'C:\Program Files (x86)\Steam\steamapps\common\Football Manager 27')
MENU_FILES='alcance_resumen alcance_seleccionado automatizacion captura_save_temprana cierre_competiciones contrastar_previa continuidad_observada coordinador_temporada diagnostico_sesion extraer_calendario extraer_temporada estado_ciclo_copia eventos_guardado fecha_anual history_export identidad_carrera identidad_multifactor identificar_guardado lectura_guardado menu_bridge menu_core motor_comparativo motor_equilibrio motor_inteligencia planificador preflight_nativo_auto puente_preflight_anual puente_temporada registro registro_0980 registro_anual registro_observado registro_previa verificar_partida wdp_cache_0982 wdp_menu_adapter wdp_read_guard_0978 wdp_safety_0982'.split()
RESIDENT_ROOT_FILES='auditar_ascendencia_observada auditar_continuidad_residente auditar_componentes_residentes auditar_identidad_local'.split()
ENGINE_FILES='alcance_anual alcance_configurable auditar_avanzado calibrar cobertura_mundial comparar contexto_club contrastar_historial contrato_nativo_anual equilibrio_anual evaluar_jugables extraer_temporada integrado_0969 inteligencia_desarrollo inteligencia_historica inteligencia_medica ligas_jugables motor_avanzado motor_comparativo motor_equilibrio motor_inteligencia movilidad_cantera perfil_alcance_anual recuperar_jugables registro_0980 transaccion_anual'.split()

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def stage_sources(out):
    out.mkdir(parents=True,exist_ok=False)
    payload=out/'wdp1_candidate'
    for src,sub,names in ((MENU,'menu',MENU_FILES),(ENGINE,'engine',ENGINE_FILES)):
        dst=payload/sub;dst.mkdir(parents=True)
        for n in names:shutil.copy2(src/(n+'.py'),dst/(n+'.py'))
        shutil.copy2(src/'MOTOR_SHA256.txt',dst/'MOTOR_SHA256.txt')
    for n in RESIDENT_ROOT_FILES:shutil.copy2(ROOT/(n+'.py'),payload/'menu'/(n+'.py'))
    evidence=payload/'menu'/'evidencia_0982';evidence.mkdir()
    for n in ('escritura.json','recarga.json'):shutil.copy2(MENU/'evidencia_0982'/n,evidence/n)
    return payload

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--game',type=Path,default=DEFAULT);p.add_argument('--output',type=Path,required=True);p.add_argument('--with-native',action='store_true');a=p.parse_args()
    if os.name!='nt':raise ValueError('Compilacion de interfaz requiere Windows y referencias FM')
    game=a.game.resolve();out=a.output.resolve()
    if out==game or out.is_relative_to(game):raise ValueError('Salida debe estar fuera de FM27')
    if not (game/'fm.exe').is_file():raise ValueError('Ruta FM27 no valida')
    if not shutil.which('dotnet'):raise ValueError('Falta SDK dotnet; no se instala nada')
    # Reuse the version/build checks of the historical installer, without calling install.
    import importlib.util
    spec=importlib.util.spec_from_file_location('legacy_installer',ROOT/'codigo/base_0949/instalar.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    m.require_closed()
    plugin=game/'BepInEx'/'plugins'/'FM27WDPMenu';cfg=json.loads((plugin/'menu_config.json').read_text(encoding='utf-8-sig'))
    saves=Path(cfg['saves']).resolve()
    if out==saves or out.is_relative_to(saves):raise ValueError('Salida debe estar fuera de games')
    m.preflight(game,Path(cfg['probe']),saves)
    payload=stage_sources(out)
    with tempfile.TemporaryDirectory(prefix='wdp-ui-build-') as td:
        build=Path(td)
        for n in ('Menu.cs','History.cs','SaveTrace.cs','Menu.csproj'):shutil.copy2(CS/n,build/n)
        with (out/'build.log').open('x',encoding='utf-8') as log:
            r=subprocess.run(['dotnet','build',str(build/'Menu.csproj'),'-c','Release',f'-p:GameDir={game}'],stdout=log,stderr=subprocess.STDOUT,timeout=600)
        if r.returncode:raise ValueError('Compilacion fallida; ver build.log. Instalacion intacta.')
        dll=build/'bin'/'Release'/'net6.0'/'FM27WDPMenu.dll'
        if not dll.is_file():raise ValueError('DLL no generada')
        shutil.copy2(dll,out/dll.name)
    if a.with_native:
        from preparar_preflight_nativo import build_readonly
        build_readonly(payload/'native')
    files={p.relative_to(out).as_posix():sha(p) for p in out.rglob('*') if p.is_file()}
    report=dict(status='MENU_CANDIDATE_STAGED_NOT_INSTALLED',files=files,game_writes=0,write_authorized=False,installation_performed=False)
    (out/'manifest.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report,indent=2));return 0
if __name__=='__main__':
    try:raise SystemExit(main())
    except (OSError,ValueError,KeyError,subprocess.SubprocessError) as e:print('BLOQUEADO:',e);raise SystemExit(1)
