"""One fixed, explicitly authorized disposable Girona integration trial.
Not an installer, automatic update, production writer or career identity proof.
"""
import copy
import json
import os
import subprocess
import sys
from pathlib import Path
from contextlib import closing, ExitStack
import preflight_anual_vivo as pf

sys.path.insert(0,str(pf.MOTOR))
from registro_diario_nativo import NativeStagingLedger, checked_plan
from transaccion_anual import native_digest, population, apply_expected

REFERENCE='0501a2c00e955cc98a3a61f553989e809c041f4a30314673d434b13eefc8495e'
SUCCESS='BETA_COPY_PERSISTENCE_VERIFIED'
TRIAL_POPULATION=64327
TRIAL_TARGETS=184
SPORTS_COPY_NAME='WDP_SPORTS_GIRONA_2028_COPY.fm'
SPORTS_RESULT_NAME='WDP_SPORTS_GIRONA_2028_RESULT.fm'


def require(ok,msg):
    if not ok: raise ValueError(msg)


def rebase(plan,loads):
    checked_plan(plan)
    require(type(loads) is int and loads>plan['loads'],'Debe cargar una copia en una nueva sesion')
    raw=copy.deepcopy(plan);raw.pop('plan_sha');raw['loads']=1
    require(native_digest(raw)==REFERENCE,'No coincide con el plan real ya verificado; no escribir')
    raw['loads']=loads;raw['plan_sha']=native_digest(raw)
    checked_plan(raw);return raw


def rebase_registered(plan,loads):
    checked_plan(plan)
    require(type(loads) is int and loads==plan['loads']+1,'Se requiere una sola carga nueva')
    raw=copy.deepcopy(plan);raw.pop('plan_sha');raw['loads']=loads;raw['plan_sha']=native_digest(raw)
    checked_plan(raw);return raw


def save_json(path,value):
    with path.open('x',encoding='utf-8') as f:
        json.dump(value,f,ensure_ascii=False,allow_nan=False,indent=2)
        f.flush();os.fsync(f.fileno())


def compact(snapshot):
    return {u:(p['dateOfBirth'],p['currentAbility'],p['potentialAbility']) for u,p in population(snapshot).items()}


def confirm(text,token):
    require(input(text+'\nEscribe '+token+': ').strip()==token,'Cancelado por operador')


def parse_result_input(text):
    """Accept a literal path or VS Code PowerShell drag-and-drop syntax; never execute it."""
    text=text.strip()
    if text.startswith("& "):
        text=text[2:].strip()
    if len(text)>=2 and text[0]==text[-1] and text[0] in ("\"", "'"):
        text=text[1:-1]
    return Path(text)


def fresh_result(path,work,protected):
    p=path.resolve(strict=True)
    require(p.parent==work.resolve() and p.suffix.lower()=='.fm' and p.is_file(),'Selecciona el resultado .fm en la carpeta de ensayo')
    require(p not in {x.resolve() for x in protected},'No es un resultado nuevo')
    require(not any(p.samefile(x) for x in protected),'El resultado es un alias de un archivo protegido')
    return p


def sports_paths(cur):
    folder=cur.resolve(strict=True).parent
    dest=folder/SPORTS_COPY_NAME;result=folder/SPORTS_RESULT_NAME
    require(not os.path.lexists(dest) and not os.path.lexists(result),
            'Ya existe copia o resultado deportivo en games: conservar y no repetir')
    return dest,result


def registered_games_paths(cur, plan):
    """One exclusive copy and result per career/cycle, in FM's games folder."""
    from uuid import UUID
    cid=plan['career'];year=plan['cycle_year']
    require(str(UUID(cid))==cid and type(year) is int and 1900<=year<=9999,'Identidad o ciclo no valido')
    folder=cur.resolve(strict=True).parent
    prefix=f'WDP_{cid}_{year}'
    dest=folder/(prefix+'_COPY.fm');result=folder/(prefix+'_RESULT.fm')
    require(not os.path.lexists(dest) and not os.path.lexists(result),'Ya existe copia o resultado de este ciclo; no repetir')
    return dest,result


def trial(report,plan,first,ch,exe,native,base,cur,guard,work,*,registered=None):
    from menu_core import challenge_valid,session,single_game,now
    from automatizacion import probe
    from registro import sha_file
    from ensayo_pa_0973 import new_load,copy_exclusive
    from lote_pa_0976 import check_disk
    from extraer_temporada import read_save
    # The archived reader is the same version used by the prior preflight.
    sys.path.insert(0,str(pf.ROOT/'dependencias'/'fmsave_01410'))
    report.update(status='BLOCKED_BEFORE_WRITE',stage='copy_prepare')
    before=population(first)
    if registered is None:
        require(len(before)==TRIAL_POPULATION and len(plan['changes'])==TRIAL_TARGETS,'Poblacion u objetivos distintos')
        rebase_plan=rebase; base_sha,current_sha=pf.BASE,pf.CURRENT; plugin=pf.PLUGIN
        token,trial_token='SOLO COPIA GIRONA 2028','SOLO_COPIA_GIRONA_2028'
        target_count=TRIAL_TARGETS
    else:
        require(registered['plan_sha']==plan['plan_sha'] and registered['checkpoint']==plan['checkpoint'] and registered['career']==plan['career'],'Plan registrado distinto')
        require(len(before)==len(plan['baseline']) and before=={p['uid']:p for p in plan['baseline']},'Poblacion inicial distinta')
        rebase_plan=rebase_registered;base_sha,current_sha=registered['baseline'],plan['checkpoint'];plugin=registered['plugin']
        token,trial_token='SOLO COPIA REGISTRADA','SOLO_COPIA_REGISTRADA'
        if registered.get('sports_trial') is True:
            from beta_anual_nativa import check_sports_plan
            check_sports_plan(plan)
            token,trial_token='SOLO COPIA DEPORTIVA GIRONA','SOLO_COPIA_DEPORTIVA_GIRONA'
        target_count=len(plan['changes'])
    rebase_plan(plan,ch['loads']+1) # Fail before creating any copy if not the verified plan.
    original_session=session(ch);native_sha=sha_file(native)[0]
    sports=registered is not None and registered.get('sports_trial') is True
    games_copy=registered is not None and registered.get('games_copy') is True
    require(not (sports and games_copy),'Modalidades incompatibles')
    dest,result_hint=sports_paths(cur) if sports else registered_games_paths(cur,plan) if games_copy else (work/'WDP_BETA_COPY.fm',work/'WDP_BETA_RESULT.fm')
    if games_copy:require(registered.get('games_paths')==(dest,result_hint),'Rutas de copia distintas de la autorizacion')
    result_folder=dest.parent
    protected=(base,cur,dest)
    def files_ok(copy_exists=True):
        require(sha_file(base)[0]==base_sha and sha_file(cur)[0]==current_sha and sha_file(exe)[0]==pf.READER_SHA and sha_file(native)[0]==native_sha,'Original o ejecutable distinto')
        if registered is not None:registered['files_guard']()
        if copy_exists:require(dest.resolve(strict=True)==dest.absolute() and sha_file(dest)[0]==current_sha and not any(dest.samefile(x) for x in (base,cur)),'Copia inicial distinta')
    def challenge():
        c=pf.read(plugin/'menu_sesion.json')
        require(challenge_valid(c,now()) and single_game(c['pid']),'Sesion no disponible: vuelve a FM y abre WDP')
        require(not (plugin/'menu_preferencia.json').exists(),'Preferencia pendiente')
        return c
    def live(expected):
        c=challenge();require(session(c)==expected,'Sesion cambiada');p=probe(exe,c['pid'])
        require(session(challenge())==expected and p['saves_loaded']==c['loads'] and p['game_date']==plan['date'],'Sesion/poblacion obsoleta')
        return p
    guard();files_ok(False);copy_exclusive(cur,dest,current_sha);files_ok()
    report['copy']=str(dest)
    print('\nDESACTIVA EL AUTOGUARDADO si esta activado. No avances de fecha ni guardes el original.',flush=True)
    confirm('Carga mediante Cargar partida (NO Guardar como) esta copia exacta:\n'+str(dest)+'\nVerifica el nombre en FM y abre WDP.', 'COPIA CARGADA')
    c=challenge();current=session(c);require(new_load(original_session,current),'No consta exactamente una nueva carga de la copia')
    p=live(current);files_ok()
    if registered is not None and registered.get('sports_rebase') is not None:
        require(registered.get('sports_trial') is True,'Rebase exclusivo del ensayo deportivo')
        plan=registered['sports_rebase'](plan,p)
        before=population(p)
        require(before=={row['uid']:row for row in plan['baseline']},'Rebase distinto de copia real')
    else:
        require(population(p)==before,'Poblacion de la copia distinta')
        plan=rebase_plan(plan,c['loads'])
    report.update(plan_sha=plan['plan_sha'],stage='copy_preflight')
    mp=work/'plan.json';pre=work/'preflight.json';journal=work/'native.jsonl';save_json(mp,plan)
    def command(*extra):
        return [str(native),'--pid',str(c['pid']),'--input',str(mp),*extra]
    def run_native(args,log):
        with log.open('x',encoding='utf-8') as f:
            r=subprocess.run(args,stdout=f,stderr=subprocess.STDOUT,timeout=300)
        require(r.returncode==0,'Componente nativo bloqueado; consulta '+str(log))
    run_native(command('--journal',str(pre)),work/'preflight.log')
    receipt=pf.read(pre);pf.check_native(receipt,plan);files_ok()
    if registered is not None:report['copy_preflight']=receipt
    require(population(live(current))==before,'Poblacion cambiada tras preflight')
    print(f'\nSOLO COPIA DESECHABLE. Se proponen {target_count} cambios de PA y cero de CA. El original NO se debe guardar.',flush=True)
    confirm('Confirma que esta cargada exactamente '+str(dest)+' y que autorizas modificar exclusivamente esa copia.', token)
    files_ok();require(population(live(current))==before and not os.path.lexists(result_hint),'Estado distinto antes de escribir')
    with ExitStack() as stack:
        if registered is None:
            ledger=stack.enter_context(closing(NativeStagingLedger(work/'native_annual_staging.sqlite3')))
            reservation=ledger.reserve(plan,receipt)
        else:
            from registro_copia_anual import CopyCycleLedger
            ledger=stack.enter_context(closing(CopyCycleLedger(registered['ledger_path'])))
            reservation=ledger.reserve(plan,receipt,registered['registry'])
        require(reservation['status']=='RESERVED_STAGING_ONLY','Operacion ya reservada; no repetir')
        reservation_path=work/'reservation.json';save_json(reservation_path,reservation)
        report.update(status='DO_NOT_SAVE_UNVERIFIED',stage='native_write',writer_started=True,game_writes=None)
        save_json(work/'intent_report.json',report)
        # No retry on timeout, error or interruption. Ledger stays reserved.
        try:
            run_native(command('--journal',str(journal),'--trial-original',str(cur),'--trial-copy',str(dest),'--trial-confirm',trial_token,'--trial-reservation',str(reservation_path),*(['--registered-copy'] if registered is not None and not registered.get('sports_trial') else [])),work/'writer.log')
        finally:
            if journal.is_file():
                rows=[json.loads(line) for line in journal.read_text(encoding='utf-8').splitlines()]
                if rows:
                    report['ledger']=ledger.record_journal(plan,rows)
        require(report.get('ledger',{}).get('status')=='HELD_PENDING_PERSISTENCE','Diario no confirma retencion; no guardar')
        expected=apply_expected(before,plan['changes']);require(population(live(current))==expected,'Poblacion posterior distinta; no guardar')
        files_ok();report.update(stage='held',status='HELD_PENDING_PERSISTENCE',game_writes=target_count)
        if sports or games_copy:
            require(not os.path.lexists(result_hint),'El resultado ya existe; no sobrescribir')
            print('\nPA VERIFICADO EN MEMORIA. Guarda COMO un TERCER archivo EXACTAMENTE en:\n'+str(result_hint)+'\nNO sobrescribas ningun archivo.',flush=True)
        else:
            require({p.resolve() for p in work.glob('*.fm')}=={dest.resolve()},'Hay otro guardado previo en la carpeta de ensayo')
            print('\nPA VERIFICADO EN MEMORIA. Guarda COMO un TERCER archivo dentro de:\n'+str(work)+'\nNombre recomendado: WDP_BETA_RESULT.fm. NO sobrescribas ningun archivo.',flush=True)
        result=fresh_result(parse_result_input(input('Arrastra aqui el nuevo archivo .fm y pulsa Enter: ')),result_folder,protected)
        if sports or games_copy:require(result==result_hint and not result_hint.is_symlink(),'Resultado distinto del nombre autorizado')
        files_ok();result_sha=sha_file(result)[0];require(result_sha!=current_sha,'Resultado identico al original')
        report.update(stage='disk',result_path=str(result),result_sha=result_sha)
        if registered is None:
            report['disk']=check_disk(read_save(cur,False),read_save(result,False),plan['changes'])
        else:
            from persistencia_anual import disk_audit
            decoded_before,decoded_result=read_save(cur,False),read_save(result,False)
            report['disk']=disk_audit(plan,decoded_before,decoded_result)
        files_ok();require(sha_file(result)[0]==result_sha,'Resultado cambiado durante lectura')
        report['status']='DISK_VERIFIED_ONLY'
        confirm('Carga mediante Cargar partida el RESULTADO nuevo (sin guardar ni avanzar):\n'+str(result),'RESULTADO RECARGADO')
        c2=challenge();after_session=session(c2);require(new_load(current,after_session),'No consta exactamente una recarga del resultado')
        post=live(after_session)
        want={u:(p['dateOfBirth'],p['currentAbility'],p['potentialAbility']) for u,p in expected.items()}
        require(compact(post)==want,'CA/PA/nacimiento tras recarga distintos')
        files_ok();require(sha_file(result)[0]==result_sha,'Resultado cambiado durante recarga')
        # This is deliberately not APPLIED in a real career ledger. The fixed
        # workspace and staging row remain blocked even after success.
        if registered is None:
            require(ledger.reserve(plan,receipt)['status']=='BLOCKED_EXISTING_UNRESOLVED_TRANSACTION','No se bloqueo la repeticion')
            status=SUCCESS
        else:
            # Use the already decoded files, but rehash them and verify the full
            # post-load population in the durable ledger before completion.
            report['verified_copy']=ledger.verify_copy(plan,rows,cur,result,post,readback_confirmed=True,
                reader=lambda path,full:decoded_before if path==cur else decoded_result)
            files_ok();require(compact(live(after_session))==want,'Sesion posterior distinta; revisar copia verificada')
            require(ledger.reserve(plan,receipt,registered['registry'])['status']=='BLOCKED_CYCLE_ALREADY_VERIFIED','No se bloqueo la repeticion')
            status=('SPORTS_COPY_PERSISTENCE_VERIFIED' if registered.get('sports_trial') is True
                    else 'REGISTERED_COPY_PERSISTENCE_VERIFIED')
        report.update(stage='complete',status=status,duplicate_blocked=True,originals_unchanged=True,copy_unchanged=True,result_live_verified=True,production_eligible=False)
    return 0


def main():
    report=dict(schema=1,tool='WDP beta candidate disposable Girona',status='BLOCKED_BEFORE_WRITE',stage='start',writer_started=False,game_writes=0,write_authorized=False,permanent_write_authorized=False,native_save_identity_verified=False)
    if os.name!='nt':print('Solo Windows.');return 1
    work=Path(os.environ['LOCALAPPDATA'])/'WDP'/'beta_copia_girona_2028'
    try:
        # Fixed workspace survives extraction of another release; never retry automatically.
        work.parent.mkdir(parents=True,exist_ok=True);work.mkdir(exist_ok=False)
    except OSError as e:
        print('Ya existe o no se pudo crear el directorio de ensayo. No repetir. '+str(e));return 1
    out=work/'beta_report.json'
    try:
        rc=pf.run(report,lambda *a:trial(*a,work))
    except (Exception,KeyboardInterrupt) as e:
        report['error']=str(e)[:3000];rc=1
        if report['status']=='ANNUAL_LIVE_PREFLIGHT_MATCH':report['status']='BLOCKED_BEFORE_WRITE'
    save_json(out,report)
    print('\n'+report['status']+'\nInforme: '+str(out),flush=True)
    if rc!=0:print('NO guardes ni avances. Si hubo una escritura, no repitas: cierra sin guardar y conserva el diario. '+report.get('error',''),flush=True)
    else:print('Ensayo en copia verificado. NO se ha habilitado el uso en carreras reales.',flush=True)
    return rc

if __name__=='__main__':raise SystemExit(main())
