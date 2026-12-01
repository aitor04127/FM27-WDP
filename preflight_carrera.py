"""General registered-career annual preflight. Read-only, no production authorization.
The current native build and user-confirmed registry/league profile are required.
"""
import argparse
import datetime as dt
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
from contextlib import closing
from pathlib import Path
import preflight_anual_vivo as pf

# Prefer the active menu code, use the motor in a separate subprocess.
sys.path.insert(0,str(pf.MENU))
sys.path.append(str(pf.MOTOR))
from registro import sha_file, snapshot_state, ancestors
from automatizacion import probe
from identificar_guardado import inventory, match_registry, same
from coordinador_temporada import choose_baseline, registered_path
from menu_core import challenge_valid, session, single_game, now
from puente_preflight_anual import prepare
from fecha_anual import assess_date
from estado_ciclo_copia import inspect_cycle
from preflight_nativo_auto import validate_receipt
from contrato_nativo_anual import compact_plan
from transaccion_anual import population
from wdp_menu_adapter import profile_for

FLAGS=dict(write_authorized=False,permanent_write_authorized=False,native_save_identity_verified=False,production_eligible=False,game_writes=0)


def require(ok,message):
    if not ok: raise ValueError(message)


def current_state(state,ch,t):
    require(state.get('status')=='KNOWN_STATE_READ_ONLY' and state.get('local_enabled') is True and all(state.get(k) is False for k in pf.FLAGS),'Carrera no registrada/habilitada o estado inseguro')
    require(all(state.get(k)==ch.get(k) for k in ('pid','nonce','loads')) and type(state.get('observed_utc')) is int and 0<=t-state['observed_utc']<=180,'Estado del menu obsoleto')
    return state


def pick_pair(reg,state,files):
    h=state['checkpoint'];chain=ancestors(reg,h)
    require(chain[0]['career']==state['career'] and chain[0]['date']==state['date'] and chain[0]['count']==state['count'],'Checkpoint ajeno')
    cur=registered_path(files,h)
    require(cur is not None,'Guardado registrado no localizado')
    base=choose_baseline(reg,state,files,annual=True)
    return cur,base


def scope_args(folder,state,base,current,explicit_profile=None):
    if (base,current)==(pf.BASE,pf.CURRENT):return [],None
    local=Path(os.environ['LOCALAPPDATA'])/'WDP'/'beta_registered'/'profiles' if os.name=='nt' and 'LOCALAPPDATA' in os.environ else None
    profile=explicit_profile or profile_for(state['career'],folder,local)
    if profile is not None and profile.is_file():
        data=pf.read(profile)
        require(data.get('career')==state['career'] and data.get('write_authorized') is False and data.get('policy')=='CONFIRMED_SELECTED_MALE_DIVISIONS','Perfil de otra carrera o incompatible')
        return ['--scope-profile',str(profile),'--career',state['career']],profile
    if explicit_profile is not None: raise ValueError('Perfil solicitado no existe')
    selection=folder/'alcance_confirmado.json'
    if selection.is_file():
        data=pf.read(selection)
        e=data.get('extraction',{})
        require((e.get('baseline'),e.get('checkpoint'))==(base,current) and data.get('write_authorized') is False,'Confirmacion de otro par')
        return ['--selection-report',str(selection)],selection
    return None,None


def make_catalog(reg,saves):
    inv=inventory(saves);rows=[]
    for h,paths in inv.items():
        known=reg.execute('SELECT 1 FROM checkpoint WHERE sha=?',(h,)).fetchone() is not None
        rows.extend(dict(path=str(p),sha=h,status='REGISTERED_FILE' if known else 'UNREGISTERED_FILE') for p in paths)
    return rows,inv


def run(folder,report,output,*,profile=None,copy_trial=False):
    require(os.name=='nt','Preflight en vivo requiere Windows')
    cfg=pf.read(folder/'menu_config.json');exe=Path(cfg['probe']).resolve();saves=Path(cfg['saves']).resolve();db=folder/'carreras.sqlite3'
    native=pf.MOTOR/'native_source'/'target'/'debug'/'wdp-annual-preflight.exe'
    require(exe.is_file() and sha_file(exe)[0]==pf.READER_SHA and native.is_file() and db.is_file(),'Lector, registro o preflight compilado no disponible')
    native_sha=sha_file(native)[0]
    print('Vuelve a FM27, abre WDP y manten la partida guardada en pausa.',flush=True)
    deadline=time.monotonic()+240;last_error='Sesion no disponible'
    while True:
        try:
            ch=pf.read(folder/'menu_sesion.json');state=current_state(pf.read(folder/'menu_estado.json'),ch,now())
            require(challenge_valid(ch,now()) and single_game(ch['pid']),'Sesion no disponible; abre WDP');break
        except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError) as e:last_error=str(e)
        require(time.monotonic()<deadline,last_error);time.sleep(2)
    key=session(ch)
    def guard():
        c=pf.read(folder/'menu_sesion.json');require(challenge_valid(c,now()) and session(c)==key and single_game(c['pid']) and not (folder/'menu_preferencia.json').exists(),'Sesion o preferencia cambiada')
    def live():
        guard();s=probe(exe,ch['pid']);guard();require(s['saves_loaded']==ch['loads'],'Carga cambiada');return s
    report.update(stage='career',career=state['career'],checkpoint=state['checkpoint'],date=state['date'])
    with closing(sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)) as reg:
        reg.row_factory=sqlite3.Row
        schedule=assess_date(reg,state,folder/'fecha_anual.json');report['schedule']=schedule
        if schedule['status']!='DATE_REACHED_READ_ONLY':report['status']=schedule['status'];return 0
        ledger_path=Path(os.environ['LOCALAPPDATA'])/'WDP'/'beta_registered'/'registered_copy_cycles.sqlite3'
        cycle=inspect_cycle(ledger_path,reg,state,schedule);report['copy_cycle']=cycle
        if cycle['status'].startswith('BLOCKED_'):report['status']=cycle['status'];return 0
        files,initial=make_catalog(reg,saves);cur,base=pick_pair(reg,state,files)
        if base is None:report['status']='WAITING_REGISTERED_BASELINE';return 0
        base_sha,base_path=base
        args,scope=scope_args(folder,state,base_sha,state['checkpoint'],profile)
        if args is None:report.update(status='WAITING_MANUAL_SCOPE',baseline=str(base_path),current=str(cur));return 0
        scope_sha=sha_file(scope)[0] if scope else None
        report.update(stage='file_gate',baseline=base_sha,current_file=str(cur),baseline_file=str(base_path))
        gate=match_registry(reg,saves,live)
        require(gate.get('status')=='REGISTERED_POPULATION_CANDIDATE' and (gate.get('career'),gate.get('checkpoint'))==(state['career'],state['checkpoint']),'Guardado actual no identificado sin ambiguedad: '+gate.get('status','?'))
        def stable_files():
            require(sha_file(cur)[0]==state['checkpoint'] and sha_file(base_path)[0]==base_sha and sha_file(exe)[0]==pf.READER_SHA and sha_file(native)[0]==native_sha,'Archivos cambiados')
            if scope:require(sha_file(scope)[0]==scope_sha,'Perfil cambiado')
            require(inventory(saves)==initial,'Inventario cambiado')
        stable_files();guard()
        report['stage']='motor';print('Calculando previa anual de la carrera (solo lectura)...',flush=True)
        with tempfile.TemporaryDirectory(prefix='wdp_registered_preflight_') as td:
            out=Path(td)/'preview.json';env=dict(os.environ,PYTHONPATH=str(pf.ROOT/'dependencias'/'fmsave_01410'),PYTHONDONTWRITEBYTECODE='1')
            p=subprocess.run([sys.executable,'-B',str(pf.MOTOR/'integrado_0969.py'),str(base_path),str(cur),str(out),*args],cwd=pf.MOTOR,env=env,capture_output=True,encoding='utf-8',errors='replace',timeout=600)
            require(p.returncode==0 and out.is_file(),'Motor: '+(p.stderr or p.stdout)[-2500:])
            first,second=live(),live();stable_files()
            prepared=prepare(reg,state,first,second,pf.read(out),folder/'fecha_anual.json',cur,base_path,make_plan=compact_plan)
        plan=prepared.pop('plan');report['prepare']=prepared
        if plan is None:report['status']=prepared['status'];return 0
        report.update(stage='native_live',targets=len(plan['changes']),plan_sha=plan['plan_sha'])
        # New dedicated report directory; never overwrite existing files.
        plan_path=output/'plan.json';receipt_path=output/'preflight.json'
        with plan_path.open('x',encoding='utf-8') as f:json.dump(plan,f,ensure_ascii=False,allow_nan=False)
        guard();stable_files()
        p=subprocess.run([str(native),'--pid',str(ch['pid']),'--input',str(plan_path),'--journal',str(receipt_path)],capture_output=True,encoding='utf-8',errors='replace',timeout=300)
        report.update(native_exit=p.returncode,native_output=(p.stdout+'\n'+p.stderr)[-3000:])
        require(p.returncode==0 and receipt_path.is_file(),'Preflight Rust bloqueado')
        receipt=pf.read(receipt_path);validate_receipt(receipt,plan)
        final=live();stable_files();require(same(second,final) and population(second)==population(final),'Poblacion cambiada')
        require(reg.execute('SELECT enabled FROM career WHERE id=?',(state['career'],)).fetchone()[0]==1,'Carrera deshabilitada')
        require(inspect_cycle(ledger_path,reg,state,schedule)==cycle and assess_date(reg,state,folder/'fecha_anual.json')==schedule,'Ciclo cambiado durante preflight')
        report.update(status='REGISTERED_ANNUAL_PREFLIGHT_MATCH',stage='complete',native=receipt,population_stable=True,**FLAGS)
        if copy_trial:
            report['status']='BLOCKED_BEFORE_WRITE'
            from beta_copia_girona import trial,confirm
            from registro_copia_anual import lineage,CopyCycleLedger
            chain=ancestors(reg,state['checkpoint'])
            require(chain[-1]['provenance']=='explicit_new_root' and all(x['provenance'] in ('explicit_new_root','explicit_descendant') for x in chain),'Ensayo universal requiere una carrera registrada expresamente, no Girona historico')
            require(state['career']!=pf.CAREER and state['checkpoint']!=pf.CURRENT and scope is not None,'No repetir ensayo historico de Girona; confirmar alcance')
            lineage(reg,plan)
            root=Path(os.environ['LOCALAPPDATA'])/'WDP'/'beta_registered';root.mkdir(parents=True,exist_ok=True)
            ledger_path=root/'registered_copy_cycles.sqlite3'
            if ledger_path.exists():
                with closing(CopyCycleLedger(ledger_path)) as l:
                    require(l.status(plan,reg)=='AVAILABLE_COPY_TRIAL','Ciclo anterior pendiente, repetido o rama incompatible')
            work=root/plan['career']/str(plan['cycle_year'])
            require(not work.exists(),'Ya existe ensayo para este ciclo; no repetir')
            confirm(f'Preflight correcto: {len(plan["changes"])} PA. No se modificara el original. Preparar una copia desechable de esta carrera?', 'PREPARAR COPIA REGISTRADA')
            guard();stable_files();require(same(final,live()),'Estado cambiado antes de preparar copia')
            work.mkdir(parents=True,exist_ok=False)
            def files_guard():
                stable_files()
                require(reg.execute('SELECT enabled FROM career WHERE id=?',(state['career'],)).fetchone()[0]==1,'Carrera deshabilitada')
            registered=dict(plan_sha=plan['plan_sha'],checkpoint=plan['checkpoint'],career=plan['career'],baseline=base_sha,plugin=folder,ledger_path=ledger_path,registry=reg,files_guard=files_guard)
            return trial(report,plan,final,ch,exe,native,base_path,cur,guard,work,registered=registered)
    return 0


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--folder',type=Path,default=pf.PLUGIN);p.add_argument('--profile',type=Path);p.add_argument('--output',type=Path);p.add_argument('--copy-trial',action='store_true')
    a=p.parse_args();output=a.output or pf.ROOT/('preflight_carrera_'+dt.datetime.now().strftime('%Y%m%d_%H%M%S_%f'));output.mkdir(parents=False,exist_ok=False)
    report=dict(schema=1,tool='WDP registered career read-only preflight',status='BLOCKED',stage='start',writer_started=False,**FLAGS)
    try:rc=run(a.folder,report,output,profile=a.profile,copy_trial=a.copy_trial)
    except (Exception,KeyboardInterrupt) as e:report['error']=str(e)[:3000];rc=1
    with (output/'report.json').open('x',encoding='utf-8') as f:json.dump(report,f,ensure_ascii=False,indent=2)
    print(report['status']);print(report.get('error',''));print('Informe:',output/'report.json');
    if rc!=0 and report.get('writer_started'):print('NO guardes ni avances. Conserva el diario y la reserva; no repitas el ciclo.')
    return rc
if __name__=='__main__':raise SystemExit(main())
