"""One reproducible release validation command; never installs or accesses FM27.
Python groups are isolated because historical modules share names. Rust optional.
"""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parent
GROUPS=(('motor','codigo/motor_y_escritores',['discover','-p','test_*.py']),
        ('menu','codigo/menu_0982',['discover','-p','test_*.py']),
        ('beta_copia','.',['test_beta_copia_girona']),
        ('beta_deportiva','.', ['test_beta_deportiva','test_previsualizar_ciclo_deportivo','test_alcance_personal']),
        ('beta_anual_nativa','.',['test_beta_anual_nativa','test_diagnosticar_poblacion_historica','test_recuperar_persistencia_deportiva']),
        ('preflight_carrera','.',['test_preflight_carrera']),
        ('menu_staging','.',['test_preparar_menu_beta']),
        ('menu_installer','.',['test_instalar_menu_beta']),
        ('copy_link','.',['test_confirmar_resultado_anual']),
        ('menu_upgrade','.',['test_actualizar_menu_beta']),
        ('save_observer','.',['test_eventos_guardado']),
        ('disk_identity','.',['test_identidad_disco','test_diagnosticar_carreras','test_diagnosticar_periodos','test_verificar_reinicio_carrera','test_diagnosticar_contraste_ui','test_diagnosticar_perfil_carrera','test_diagnosticar_ventana_liga','test_diagnosticar_limites_liga','test_diagnosticar_oficiales','test_previsualizar_rendimiento_oficial','test_identidad_carrera','test_auditar_ascendencia_observada','test_auditar_continuidad_residente','test_auditar_calendario_candidato']),
        ('resident_local_identity','.', ['test_auditar_identidad_local','test_auditar_componentes_residentes','test_auditar_ramas_residentes','test_auditar_enlace_save_temprano','test_evidencia_continuidad_real_windows']))
BLOCKERS=('native_windows_build_and_live_preflight','native_career_identity_and_lineage',
          'production_writer_and_real_applied_ledger','automatic_selected_division_mapping',
          'rolling_12_month_stats_and_generic_historical_model','menu_and_installation_end_to_end')


def run_command(command,cwd,env,log,timeout):
    try:
        proc=subprocess.run(command,cwd=cwd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=timeout)
        content=proc.stdout.decode('utf-8',errors='replace');code=proc.returncode
    except (OSError,subprocess.TimeoutExpired) as exc:
        content=str(exc);code=-1
    log.write_text(content,encoding='utf-8')
    match=re.search(r'Ran (\d+) tests? in ',content)
    return dict(exit_code=code,tests=int(match[1]) if match else None,log=log.name,status='PASS' if code==0 else 'FAIL')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rust',action='store_true',help='Compile and test only; no live process access')
    parser.add_argument('--output',type=Path,required=True,help='New report directory (must not exist)')
    a=parser.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
    env=os.environ.copy();env['PYTHONDONTWRITEBYTECODE']='1'
    env['PYTHONPATH']=os.pathsep.join([str(ROOT/'dependencias/fmsave_01410'),env.get('PYTHONPATH','')]).rstrip(os.pathsep)
    results={}
    for name,cwd,args in GROUPS:
        print('Validando',name,flush=True)
        results[name]=run_command([sys.executable,'-B','-m','unittest',*args],ROOT/cwd,env,out/(name+'.log'),300)
    native=ROOT/'codigo/motor_y_escritores/native_source'
    cargo=shutil.which('cargo')
    if a.rust and cargo:
        results['rust_test']=run_command([cargo,'test','--locked','-p','wdp-annual-preflight'],native,env,out/'rust_test.log',1200)
        if results['rust_test']['status']=='PASS':
            results['rust_build']=run_command([cargo,'build','--locked','-p','wdp-annual-preflight'],native,env,out/'rust_build.log',1200)
    else:results['rust_test']=dict(status='NOT_RUN',reason='Cargo missing' if a.rust else 'Not requested')
    report=dict(schema=1,utc=dt.datetime.now(dt.timezone.utc).isoformat(),python=sys.version,checks=results,
                release_status='NOT_READY_FOR_PRODUCTION',remaining=list(BLOCKERS),write_authorized=False,game_writes=0)
    (out/'release_report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2),flush=True)
    return int(any(x['status']=='FAIL' for x in results.values()) or (a.rust and results['rust_test']['status']!='PASS'))
if __name__=='__main__':raise SystemExit(main())
