"""WDP 490ecea: one live read-only preflight on the known Girona test.
Run from the root of the already compiled project. No installation or save writes.
"""
import datetime as dt
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time
from contextlib import closing

ROOT=Path(__file__).resolve().parent
MENU=ROOT/'codigo'/'menu_0982'
MOTOR=ROOT/'codigo'/'motor_y_escritores'
PLUGIN=Path(r'C:\Program Files (x86)\Steam\steamapps\common\Football Manager 27\BepInEx\plugins\FM27WDPMenu')
READER_SHA='e43159f56e2a69dbf60dc046f82be4bf71068738a170a26f9e957ed59ee4d26c'
BASE='90ba374e90967833f927f1aaaa6ef84b1f67c250e2270cf7563d087ca9d106f6'
CURRENT='0680bef63fb5ddf37a26504c130d0f52e1aa8811623fce4a2897f95d1c3a9af6'
CAREER='fa9aeba8-7eac-5abc-adb3-7f614495edc7'
FLAGS=('write_authorized','native_save_identity_verified','season_closure_verified','ui_authorized')

def require(ok,msg):
    if not ok: raise ValueError(msg)

def read(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))

def valid_menu(s,ch,now):
    return (s.get('status')=='KNOWN_STATE_READ_ONLY' and
        all(s.get(k) is False for k in FLAGS) and s.get('local_enabled') is True and
        all(s.get(k)==ch.get(k) for k in ('pid','nonce','loads')) and
        type(s.get('observed_utc')) is int and 0<=now-s['observed_utc']<=180 and
        (s.get('checkpoint'),s.get('career'),s.get('date'),s.get('count'))==(CURRENT,CAREER,20280621,64327) and
        s.get('evaluation',{}).get('status')=='PREVIEW_CACHED' and
        s['evaluation'].get('motor')=='0.9.69' and s['evaluation'].get('evaluated')==3567)

def check_native(receipt,plan):
    require(receipt.get('status')=='ANNUAL_LIVE_PREFLIGHT_MATCH' and
        receipt.get('plan_sha')==plan['plan_sha'] and
        receipt.get('players')==len(plan['baseline']) and
        receipt.get('targets')==len(plan['changes']) and
        receipt.get('batches')==(len(plan['changes'])+255)//256 and
        type(receipt.get('writes')) is int and receipt['writes']==0 and
        all(receipt.get(k) is False for k in ('native_save_identity_verified','permanent_write_authorized','write_authorized')),
        'Recibo nativo no coincide con el plan')

def run(report, consumer=None):
    require(os.name=='nt','Este ensayo en vivo requiere Windows.')
    require((MENU/'puente_preflight_anual.py').is_file() and (MOTOR/'integrado_0969.py').is_file(),
            'Coloca los dos archivos del lanzador en la raiz del proyecto 490ecea ya compilado.')
    sys.path.insert(0,str(MENU));sys.path.append(str(MOTOR))
    from registro import sha_file
    from menu_core import challenge_valid,session,single_game,now
    from automatizacion import probe
    from puente_preflight_anual import prepare
    from contrato_nativo_anual import compact_plan
    from transaccion_anual import population
    cfg=read(PLUGIN/'menu_config.json')
    exe=Path(cfg['probe']).resolve(); saves=Path(cfg['saves'])
    base=saves/'GIRONA_TEST_MUNDIAL_v086.fm'; cur=saves/'GIRONA_TEST_2028v086.fm'
    db=PLUGIN/'carreras.sqlite3'
    native=MOTOR/'native_source'/'target'/'debug'/'wdp-annual-preflight.exe'
    require(native.is_file(),'No encuentro el ejecutable compilado: '+str(native))
    require(exe.name.lower()=='fmlibre-probe.exe' and exe.is_file() and db.is_file(),'Lector o registro instalado no disponible')
    def files_ok():
        require(sha_file(exe)[0]==READER_SHA and sha_file(base)[0]==BASE and sha_file(cur)[0]==CURRENT,
                'Guardado de referencia o lector diferente; no se ejecuta.')
    report['stage']='reference_files';files_ok()
    report['stage']='menu_session'
    print('Vuelve a FM27 y deja WDP > Temporada abierto. No avances ni guardes.',flush=True)
    deadline=time.monotonic()+240
    while True:
        try:
            ch=read(PLUGIN/'menu_sesion.json');state=read(PLUGIN/'menu_estado.json')
            if challenge_valid(ch,now()) and valid_menu(state,ch,now()) and single_game(ch['pid']):break
        except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError):pass
        require(time.monotonic()<deadline,'No se obtuvo una previa vigente de Girona en la misma sesion.')
        time.sleep(2)
    def guard():
        c=read(PLUGIN/'menu_sesion.json')
        require(challenge_valid(c,now()) and session(c)==session(ch) and single_game(ch['pid']),
                'Sesion cambiada o latido no vigente; vuelve a FM27 y repite solo este ensayo.')
        require(not (PLUGIN/'menu_preferencia.json').exists(),'Preferencia pendiente')
    pid=ch['pid'];report.update(pid=pid,date=state['date'],checkpoint=state['checkpoint'])
    guard()
    with tempfile.TemporaryDirectory(prefix='wdp_annual_live_') as td:
        tmp=Path(td);result=tmp/'result.json';plan_file=tmp/'plan.json';journal=tmp/'native.jsonl'
        env=os.environ.copy()
        env['PYTHONDONTWRITEBYTECODE']='1'
        env['PYTHONPATH']=str(ROOT/'dependencias'/'fmsave_01410')
        report['stage']='motor';print('Calculando previa de referencia (solo lectura)...',flush=True)
        p=subprocess.run([sys.executable,'-B',str(MOTOR/'integrado_0969.py'),str(base),str(cur),str(result)],
                         cwd=MOTOR,env=env,capture_output=True,encoding='utf-8',errors='replace',timeout=600)
        require(p.returncode==0 and result.is_file(),'Motor: '+(p.stderr or p.stdout)[-2500:])
        guard();files_ok()
        report['stage']='snapshots';print('Leyendo poblacion dos veces...',flush=True)
        first=probe(exe,pid);guard();second=probe(exe,pid);guard()
        report['stage']='prepare'
        with closing(sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)) as reg:
            reg.row_factory=sqlite3.Row
            prepared=prepare(reg,state,first,second,read(result),tmp/'default_20_junio.json',cur,base,make_plan=compact_plan)
        plan=prepared.pop('plan');report['prepare']=prepared
        require(plan is not None,'No hay plan anual elegible para preflight.')
        report['plan_sha']=plan['plan_sha'];report['targets']=len(plan['changes'])
        with plan_file.open('x',encoding='utf-8') as f:json.dump(plan,f,ensure_ascii=False,allow_nan=False)
        guard();files_ok()
        report['stage']='native_live';print('Ejecutando preflight Rust de solo lectura...',flush=True)
        p=subprocess.run([str(native),'--pid',str(pid),'--input',str(plan_file),'--journal',str(journal)],
                         capture_output=True,encoding='utf-8',errors='replace',timeout=300)
        report['native_exit']=p.returncode
        report['native_output']=(p.stdout+'\n'+p.stderr)[-3000:]
        require(p.returncode==0 and journal.is_file(),'Preflight Rust bloqueado: '+report['native_output'])
        receipt=read(journal);report['native']=receipt;check_native(receipt,plan)
        guard();files_ok()
        report['stage']='final_read'
        final=probe(exe,pid);guard()
        require((first['game_date'],first['build'],first['saves_loaded'])==(final['game_date'],final['build'],final['saves_loaded'])
                and population(first)==population(final),'Poblacion o sesion cambiada durante el ensayo')
        report.update(stage='complete',status='ANNUAL_LIVE_PREFLIGHT_MATCH',population_stable=True)
        if consumer is not None:
            return consumer(report, plan, first, ch, exe, native, base, cur, guard)
    return 0

def main():
    report=dict(schema=1,tool='WDP 490ecea live annual preflight',status='BLOCKED',
                write_authorized=False,native_save_identity_verified=False,permanent_write_authorized=False,game_writes=0)
    out=ROOT/('preflight_anual_vivo_'+dt.datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json')
    try: rc=run(report)
    except Exception as e:
        report['error']=str(e)[:3000];rc=1
    with out.open('x',encoding='utf-8') as f:json.dump(report,f,ensure_ascii=False,indent=2)
    print(report['status'],flush=True)
    if 'error' in report:print(report['error'],flush=True)
    print('Informe:',out,flush=True)
    return rc

if __name__=='__main__':raise SystemExit(main())
