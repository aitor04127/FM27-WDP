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


def scope_args(folder,state,base,current,explicit_profile=None,*,allow_personal=False):
    if (base,current)==(pf.BASE,pf.CURRENT):return [],None
    local=Path(os.environ['LOCALAPPDATA'])/'WDP'/'beta_registered'/'profiles' if os.name=='nt' and 'LOCALAPPDATA' in os.environ else None
    profile=explicit_profile or profile_for(state['career'],folder,local)
    if profile is not None and profile.is_file():
        data=pf.read(profile)
        from alcance_personal import POLICY as PERSONAL_POLICY
        policies={'CONFIRMED_SELECTED_MALE_DIVISIONS'} | ({PERSONAL_POLICY} if allow_personal else set())
        require(data.get('career')==state['career'] and data.get('write_authorized') is False and data.get('policy') in policies,'Perfil de otra carrera o incompatible')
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


def check_copy_inventory(saves,initial,allowed=()):
    """Only exclude exact newly reserved paths, not existing entries or aliases."""
    scanned=inventory(saves)
    original_paths={p for paths in initial.values() for p in paths}
    permitted=set()
    for path in allowed:
        require(path.parent==saves.resolve() and path not in original_paths,'Ruta reservada incompatible')
        if os.path.lexists(path):
            require(path.is_file() and not path.is_symlink() and path.resolve()==path,'Ruta reservada no regular')
            require(not any(path.samefile(p) for p in original_paths),'Copia o resultado es alias de original')
            permitted.add(path)
    filtered={h:[p for p in paths if p not in permitted] for h,paths in scanned.items()}
    require({h:paths for h,paths in filtered.items() if paths}==initial,'Inventario cambiado')


def prepare_official_registered(reg, state, schedule, cycle, settings, first, last, profile, read, guard):
    """Compute official proposals and build the existing native plan for a registered COPY.
    The profile and registered state are explicit; no local UUID is promoted here.
    The caller still performs native preflight, copy confirmation and durable reservation.
    """
    from registro import identify
    from previsualizar_ciclo_deportivo import build_local_report
    from capturar_beta_deportiva import from_saves
    from diagnosticar_ventana_liga import FIRST_SEASON
    require(schedule['status']=='DATE_REACHED_READ_ONLY','Fecha anual no alcanzada')
    a,b=sha_file(first)[0],sha_file(last)[0]
    chain=ancestors(reg,b)
    require(b==state['checkpoint'] and a in {x['sha'] for x in chain[1:]},'Par anual no registrado')
    require(all(x['career']==state['career'] and x['build']==chain[0]['build'] for x in chain),'Ascendencia ajena')
    require(cycle['status'] in ('NO_COPY_LEDGER','NO_COPY_CYCLE','COPY_LINEAGE_CANDIDATE'),'Ciclo experimental bloqueado')
    if cycle['status']=='COPY_LINEAGE_CANDIDATE':
        require(cycle['result_sha'] in {x['sha'] for x in ancestors(reg,a)},'Base anterior al resultado verificado')
    start=dt.datetime.strptime(str(next(x['date'] for x in chain if x['sha']==a)),'%Y%m%d').date()
    end=dt.date.fromisoformat(schedule['game_date']);due=dt.date.fromisoformat(schedule['due_date'])
    previous=due.replace(year=due.year-1);days=(end-start).days
    require(previous<=start<due<=end,'Ventana fuera del ciclo')
    options={}
    if not 365<=days<=366:
        require(0<days<365 and start.isoformat()==schedule['first_registered_date'] and end.year==due.year,'Ventana anual incompleta')
        options['initial_window']=dict(policy=FIRST_SEASON,reference_date=start.isoformat(),due_date=due.isoformat())
    def stable():
        guard()
        require(sha_file(first)[0]==a and sha_file(last)[0]==b and assess_date(reg,state,settings)==schedule,'Archivos o calendario cambiados')
    stable()
    before=read()
    report=from_saves(first,last,None,build_local_report,confirmed_profile=profile,career=state['career'],**options)
    stable();after=read()
    require(same(before,after),'Poblacion cambiada durante evaluacion deportiva')
    match=identify(reg,after)
    require(match['status']=='KNOWN_POPULATION_STATE' and (match['matches'][0]['career'],match['matches'][0]['sha'])==(state['career'],b),'Estado registrado cambiado')
    require(reg.execute('SELECT enabled FROM career WHERE id=?',(state['career'],)).fetchone()[0]==1,'Carrera deshabilitada')
    require(report.get('estado')=='PREVISUALIZACION_SUPERVISADA' and report.get('write_authorized') is False and type(report.get('game_writes')) is int and report['game_writes']==0 and (report['origen'],report['final'],report['ventana'])==(a,b,[start.isoformat(),end.isoformat()]),'Informe deportivo ajeno')
    require(report.get('initial_window')==options.get('initial_window'),'Contrato de ventana distinto')
    scope=report['confirmed_profile_scope'];require(scope['write_authorized'] is False,'Alcance inseguro')
    targets=report['pa_targets_candidate'];changes=targets['targets']
    require(targets['write_authorized'] is False and targets['production_eligible'] is False and targets['game_writes']==0 and targets['count']==len(changes),'Propuestas PA inseguras')
    plan=compact_plan(schedule,state,after,changes) if changes else None
    stable()
    return dict(status='OFFICIAL_REGISTERED_PREFLIGHT_PLAN_ONLY' if plan else 'NO_PREFLIGHT_TARGETS_NOT_APPLIED',plan=plan,
                baseline=a,checkpoint=b,target_count=len(changes),sports_summary={k:report[k] for k in ('clubes','evaluados','reparto')},confirmed_profile_scope=scope,**FLAGS)


def observed_context(db,graph,ch,settings):
    """Only the exact current LOAD receipt, never an old matching population."""
    from eventos_guardado import observer_cursor
    from auditar_continuidad_residente import validated_receipts
    from auditar_componentes_residentes import describe
    from fecha_anual import schedule as annual_schedule,load_settings
    if db.execute('PRAGMA user_version').fetchone()[0]!=2:
        return dict(status='WAITING_LOCAL_ANNUAL_MIGRATION')
    cursor=observer_cursor(ch)
    rows,invalid,conflict=validated_receipts(graph)
    if cursor is None or invalid or conflict:return dict(status='BLOCKED_LOCAL_RECEIPTS')
    matches=[r for r in rows if (r['run'],r['seq'])==cursor and r['operation']=='LOAD' and
             (r['pid'],r['nonce'],r['loads'])==session(ch)]
    if len(matches)!=1:return dict(status='WAITING_CURRENT_OBSERVED_LOAD')
    receipt=matches[0];sha=receipt['sha']
    path=describe(graph,sha).get('requested_root_path',{})
    if path.get('status')!='REQUESTED_PATH_LOAD_CORROBORATED_ONLY':return dict(status='BLOCKED_LOCAL_PATH')
    members=[db.execute('SELECT id FROM local_member WHERE sha=?',(h,)).fetchone() for h in path['path']]
    if not members or any(r is None for r in members) or len({r[0] for r in members})!=1:return dict(status='WAITING_LOCAL_UUID')
    cid=members[0][0];row=db.execute('SELECT root,first_reference_date FROM local_identity WHERE id=?',(cid,)).fetchone()
    if row is None or row[0]!=path['observed_root']:return dict(status='BLOCKED_LOCAL_UUID_ROOT')
    import uuid
    require(str(uuid.UUID(cid))==cid,'UUID local invalido')
    date=graph['node_metadata'][sha][1];month,day=load_settings(settings)
    cal=annual_schedule(date,row[1],month,day)
    return dict(status='LOCAL_OBSERVED_DUE' if cal['status']=='DATE_REACHED_READ_ONLY' else 'LOCAL_ANNUAL_NOT_DUE',
                sha=sha,local_observed_uuid=cid,date=date,receipt=receipt,calendar=cal)


def observed_file(graph,saves,sha):
    """Resolve only previously captured absolute aliases inside the saves folder."""
    paths=[]
    for item in graph.get('path_index',{}).values():
        for v in item['versions']:
            if v['sha']!=sha:continue
            p=Path(v['path'])
            if not p.is_absolute() or p.is_symlink() or p.suffix.lower()!='.fm':continue
            if p.is_file() and p.resolve().parent==saves.resolve() and sha_file(p)[0]==sha:paths.append(p.resolve())
    return sorted(set(paths))[0] if paths else None


def prepare_observed_plan(context, preview, first, second, decoded):
    """Bind official proposals to the current complete live/disk population.
    The wire plan is consumed ONLY by the separately packaged read-only binary.
    """
    from lectura_guardado import compare
    from contrato_nativo_anual import compact_observed_plan
    require(context['status']=='LOCAL_OBSERVED_DUE' and preview['status']=='LOCAL_ANNUAL_OFFICIAL_PREVIEW_ONLY','Ciclo local no elegible')
    require(same(first,second),'Poblacion local cambiada')
    cid,sha,date=(context[k] for k in ('local_observed_uuid','sha','date'))
    cal=context['calendar']
    require((preview['local_observed_uuid'],preview['checkpoint_sha'],preview['checkpoint_date'],preview['cycle_year'],preview['due_date'])==(cid,sha,cal['game_date'],cal['cycle_year'],cal['due_date']),'Previa de otro ciclo local')
    require(decoded['sha']==sha and second['game_date']==date and second['saves_loaded']==context['receipt']['loads'],'Sesion o guardado local distinto')
    match=compare(decoded,first,second)
    require(match['undecoded']==0 and match['matched']==len(second['players']),'Cobertura local incompleta')
    sports=preview['sports_preview'];targets=sports['pa_targets_candidate'];changes=targets['targets']
    require(sports['estado']=='PREVISUALIZACION_SUPERVISADA' and sports['write_authorized'] is False and sports['game_writes']==0 and sports['final']==sha and sports['origen']==preview['baseline_sha'] and sports['ventana']==[preview['baseline_date'],preview['checkpoint_date']],'Informe local ajeno')
    require(targets['write_authorized'] is False and targets['production_eligible'] is False and targets['game_writes']==0 and targets['count']==len(changes),'Propuestas PA inseguras')
    state=dict(status='LOCAL_OBSERVED_STATE_READ_ONLY',career=cid,checkpoint=sha,date=date,loads=second['saves_loaded'],count=len(second['players']),pid=context['receipt']['pid'],registration_authorized=False,native_lineage_verified=False,**FLAGS)
    plan=compact_observed_plan(dict(cal,career=cid,checkpoint=sha),state,second,changes) if changes else None
    return state,plan


def run_observed(folder,report,output):
    """One read-only local annual pipeline, no production registry admission or copy writer."""
    from auditar_identidad_local import NAME
    from auditar_ascendencia_observada import audit
    from registro_observado import local_observation_folder
    from previsualizar_ciclo_deportivo import ro,assess_local_pair,choose_local_baseline,preview_local_pair
    from eventos_guardado import observer_cursor
    from lectura_guardado import decode
    from preflight_nativo_auto import NativePreflight
    require(os.name=='nt','Preflight observado requiere Windows')
    cfg=pf.read(folder/'menu_config.json');exe=Path(cfg['probe']).resolve();saves=Path(cfg['saves']).resolve()
    require(exe.is_file() and sha_file(exe)[0]==pf.READER_SHA,'Lector no disponible')
    local=local_observation_folder();store=local/NAME;settings=folder/'fecha_anual.json'
    require((local/'automatic_observation.enabled').is_file() and store.is_file() and not store.is_symlink(),'Observacion local no disponible')
    ch=pf.read(folder/'menu_sesion.json');key=session(ch);cursor=observer_cursor(ch)
    def guard():
        c=pf.read(folder/'menu_sesion.json')
        require(challenge_valid(c,now()) and session(c)==key and cursor is not None and observer_cursor(c)==cursor and single_game(c['pid']) and not (folder/'menu_preferencia.json').exists(),'Sesion o evento observado cambiado')
        require((local/'automatic_observation.enabled').is_file() and sha_file(exe)[0]==pf.READER_SHA,'Observacion o lector cambiado')
    def live():
        guard();s=probe(exe,ch['pid']);guard();require(s['saves_loaded']==ch['loads'],'Carga cambiada');return s
    def graph_now():
        guard();g=audit(folder,[],local,persistent_only=True)['graph'];guard();return g
    def context_now(g):
        with closing(ro(store)) as db:
            db.execute('BEGIN');return observed_context(db,g,ch,settings)
    graph=graph_now();ctx=context_now(graph);report['local_context']=ctx
    report['status']=ctx['status']
    if ctx['status']!='LOCAL_OBSERVED_DUE':return 0
    sha=ctx['sha'];cur=observed_file(graph,saves,sha)
    if cur is None:report['status']='WAITING_CURRENT_OBSERVED_FILE';return 0
    with closing(ro(store)) as db:
        db.execute('BEGIN');base,result=choose_local_baseline(db,graph,settings,cur,sha)
    if base is None:report.update(status=result['status'],baseline_gate=result);return 0
    a=sha_file(base)[0]
    def pair(h1,h2):
        g=graph_now()
        require(context_now(g)==ctx,'Contexto local cambiado')
        with closing(ro(store)) as db:
            db.execute('BEGIN');return assess_local_pair(db,g,settings,h1,h2)
    first=live();initial_gate=pair(a,sha)
    preview=preview_local_pair(pair,base,cur,automatic=True);report['sports_status']=preview['status']
    if preview['status']!='LOCAL_ANNUAL_OFFICIAL_PREVIEW_ONLY':report['status']=preview['status'];return 0
    decoded=decode(cur);second=live()
    state,plan=prepare_observed_plan(ctx,preview,first,second,decoded)
    require(sha_file(base)[0]==a and sha_file(cur)[0]==sha and pair(a,sha)==initial_gate,'Archivos o ciclo local cambiados')
    report.update(baseline=a,checkpoint=sha,target_count=len(plan['changes']) if plan else 0)
    if plan is None:report['status']='NO_PREFLIGHT_TARGETS_NOT_APPLIED';return 0
    def stable_read():
        require(sha_file(base)[0]==a and sha_file(cur)[0]==sha and pair(a,sha)==initial_gate,'Archivos o ciclo local cambiados')
        return live()
    # No plan export, no staging, no copy flags. Only verified read-only package.
    native=NativePreflight(folder/'wdp1_candidate'/'native')(plan,state,stable_read)
    report.update(native=native,plan_sha=plan['plan_sha'],status='LOCAL_OFFICIAL_NATIVE_PREFLIGHT_ONLY' if native['status']=='ANNUAL_LIVE_PREFLIGHT_MATCH' else native['status'])
    return 0


def run(folder,report,output,*,profile=None,copy_trial=False,official=False):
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
        args,scope=scope_args(folder,state,base_sha,state['checkpoint'],profile,allow_personal=official)
        if args is None or (official and '--scope-profile' not in args):report.update(status='WAITING_CONFIRMED_PROFILE' if official else 'WAITING_MANUAL_SCOPE',baseline=str(base_path),current=str(cur));return 0
        scope_sha=sha_file(scope)[0] if scope else None
        report.update(stage='file_gate',baseline=base_sha,current_file=str(cur),baseline_file=str(base_path))
        gate=match_registry(reg,saves,live)
        require(gate.get('status')=='REGISTERED_POPULATION_CANDIDATE' and (gate.get('career'),gate.get('checkpoint'))==(state['career'],state['checkpoint']),'Guardado actual no identificado sin ambiguedad: '+gate.get('status','?'))
        def stable_files(allowed=()):
            require(sha_file(cur)[0]==state['checkpoint'] and sha_file(base_path)[0]==base_sha and sha_file(exe)[0]==pf.READER_SHA and sha_file(native)[0]==native_sha,'Archivos cambiados')
            if scope:require(sha_file(scope)[0]==scope_sha,'Perfil cambiado')
            check_copy_inventory(saves,initial,allowed)
        stable_files();guard()
        report['stage']='motor';print('Calculando previa anual de la carrera (solo lectura)...',flush=True)
        if official:
            prepared=prepare_official_registered(reg,state,schedule,cycle,folder/'fecha_anual.json',base_path,cur,pf.read(scope),live,stable_files)
            second=live();stable_files()
        else:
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
            from beta_copia_girona import trial,confirm,registered_games_paths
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
            games_paths=registered_games_paths(cur,plan) if official else ()
            work.mkdir(parents=True,exist_ok=False)
            def files_guard():
                allowed=games_paths if report.get('stage') in ('held','disk','complete') else games_paths[:1]
                stable_files(allowed)
                require(reg.execute('SELECT enabled FROM career WHERE id=?',(state['career'],)).fetchone()[0]==1,'Carrera deshabilitada')
            registered=dict(plan_sha=plan['plan_sha'],checkpoint=plan['checkpoint'],career=plan['career'],baseline=base_sha,plugin=folder,ledger_path=ledger_path,registry=reg,files_guard=files_guard,games_copy=official,games_paths=games_paths)
            return trial(report,plan,final,ch,exe,native,base_path,cur,guard,work,registered=registered)
    return 0


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--folder',type=Path,default=pf.PLUGIN);p.add_argument('--profile',type=Path);p.add_argument('--output',type=Path);p.add_argument('--copy-trial',action='store_true');p.add_argument('--official',action='store_true',help='Motor oficial con perfil confirmado; misma proteccion de copia');p.add_argument('--observed',action='store_true',help='Flujo local oficial exclusivamente de lectura')
    a=p.parse_args()
    if a.observed and (a.copy_trial or a.official or a.profile):p.error('Modo observado exclusivamente de lectura, sin copia ni perfil registrado')
    output=a.output or pf.ROOT/('preflight_carrera_'+dt.datetime.now().strftime('%Y%m%d_%H%M%S_%f'));output.mkdir(parents=False,exist_ok=False)
    report=dict(schema=1,tool='WDP local observed annual preflight' if a.observed else 'WDP registered career read-only preflight',status='BLOCKED',stage='start',writer_started=False,**FLAGS)
    try:rc=run_observed(a.folder,report,output) if a.observed else run(a.folder,report,output,profile=a.profile,copy_trial=a.copy_trial,official=a.official)
    except (Exception,KeyboardInterrupt) as e:
        if a.observed:report['status']='BLOCKED_LOCAL_OBSERVED_PREFLIGHT'
        report['error']=str(e)[:3000];rc=1
    with (output/'report.json').open('x',encoding='utf-8') as f:json.dump(report,f,ensure_ascii=False,indent=2)
    print(report['status']);print(report.get('error',''));print('Informe:',output/'report.json');
    if rc!=0 and report.get('writer_started'):print('NO guardes ni avances. Conserva el diario y la reserva; no repitas el ciclo.')
    return rc
if __name__=='__main__':raise SystemExit(main())
