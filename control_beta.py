"""One external supervised beta control; does not install or change FM files."""
import argparse
import datetime as dt
import os
import subprocess
import sys
from pathlib import Path
from contextlib import closing
import preflight_carrera as w
from registro import connect
from continuidad_observada import parent_hint


def register(folder):
    cfg=w.pf.read(folder/'menu_config.json');exe=Path(cfg['probe']).resolve()
    w.require(w.sha_file(exe)[0]==w.pf.READER_SHA,'Lector incompatible')
    from beta_copia_girona import parse_result_input
    saves=Path(cfg['saves']).resolve();save=parse_result_input(input('Arrastra el guardado .fm cargado (en games): ')).resolve()
    w.require(save.is_file() and save.parent==saves and save.suffix.lower()=='.fm','Guardado ajeno a la carpeta games')
    from confirmar_resultado_anual import find_verified,enroll_loaded
    ledger=Path(os.environ['LOCALAPPDATA'])/'WDP'/'beta_registered'/'registered_copy_cycles.sqlite3'
    if find_verified(ledger,w.sha_file(save)[0]) is not None:
        return enroll_loaded(folder,save,ledger)
    with closing(connect(folder/'carreras.sqlite3')) as reg:
        rows=reg.execute('SELECT c.sha,c.name,c.date,r.label FROM checkpoint c JOIN career r ON c.career=r.id ORDER BY c.date DESC,c.name').fetchall()
    hint=None
    try:
        hint=parent_hint(w.pf.read(folder/'menu_estado.json'),w.pf.read(folder/'menu_sesion.json'),w.now(),w.sha_file(save)[0])
    except (OSError,ValueError,TypeError,KeyError):pass
    print('0 - Nueva carrera, sin heredar historial')
    for i,r in enumerate(rows,1):
        print(f'{i} - {r["label"]} | {r["date"]} | {r["name"]} | {r["sha"][:12]}'+ (" [continuidad observada; confirmar]" if r["sha"]==hint else ""))
    i=int(input('Selecciona 0 o el padre real de la carrera: '));w.require(0<=i<=len(rows),'Seleccion invalida')
    args=['--new',input('Nombre de carrera: ').strip()] if i==0 else ['--parent',rows[i-1]['sha']]
    print('El alta solo modifica el registro local. Activa WDP desde el menu tras el alta. No guarda ni modifica FM.',flush=True)
    return subprocess.call([sys.executable,'-B',str(w.pf.MENU/'alta_carrera.py'),'--folder',str(folder),'--save',str(save),*args])


def configure(folder):
    cfg=w.pf.read(folder/'menu_config.json');ch=w.pf.read(folder/'menu_sesion.json');state=w.current_state(w.pf.read(folder/'menu_estado.json'),ch,w.now())
    w.require(w.challenge_valid(ch,w.now()) and w.single_game(ch['pid']),'Sesion no vigente')
    with closing(connect(folder/'carreras.sqlite3')) as reg:
        files,_=w.make_catalog(reg,Path(cfg['saves']));cur,base=w.pick_pair(reg,state,files)
    w.require(base is not None,'No hay un antecesor anual registrado; conserva el guardado inicial y juega hasta la fecha anual')
    w.require((base[0],state['checkpoint'])!=(w.pf.BASE,w.pf.CURRENT),'No repetir Girona historico')
    root=Path(os.environ['LOCALAPPDATA'])/'WDP'/'beta_registered'/'profiles';root.mkdir(parents=True,exist_ok=True)
    out=root/('alcance_perfil_'+state['career']+'.json');w.require(not out.exists(),'Ya existe perfil; conservarlo. Si cambian las ligas, respaldar y confirmar de nuevo expresamente.')
    return subprocess.call([sys.executable,'-B',str(w.pf.MOTOR/'alcance_configurable.py'),str(base[1]),str(cur),'--career',state['career'],'--profile-output',str(out)],cwd=w.pf.MOTOR)


def configure_initial(folder,manifest=None):
    cfg=w.pf.read(folder/'menu_config.json');ch=w.pf.read(folder/'menu_sesion.json');state=w.current_state(w.pf.read(folder/'menu_estado.json'),ch,w.now())
    w.require(w.challenge_valid(ch,w.now()) and w.single_game(ch['pid']),'Sesion no vigente')
    with closing(connect(folder/'carreras.sqlite3')) as reg:
        files,_=w.make_catalog(reg,Path(cfg['saves']));cur,_=w.pick_pair(reg,state,files)
    root=Path(os.environ['LOCALAPPDATA'])/'WDP'/'beta_registered'/'profiles';root.mkdir(parents=True,exist_ok=True)
    out=root/('alcance_perfil_'+state['career']+'.json')
    w.require(not out.exists(),'Ya existe perfil; no sustituir')
    if manifest is not None:
        import json
        from alcance_personal import capture,bind,digest
        data=w.pf.read(manifest)
        w.require(digest(cur)==state['checkpoint']==data['baseline'],'Manifiesto de otro checkpoint')
        initial=capture(cur,data['season'],{r['ref'] for r in data['groups']})
        print('Grupos iniciales: '+str(len(data['groups']))+'; clubes: '+str(sum(len(r['clubs']) for r in data['groups'])))
        for r in data['groups']:print(r['label'],len(r['clubs']))
        profile=bind(data,initial,state['career'],input('Confirma que estos grupos corresponden a TODAS las ligas masculinas jugables (CONFIRMAR ALCANCE): ').strip()=='CONFIRMAR ALCANCE')
        w.require(digest(cur)==state['checkpoint'] and session_valid(folder,ch),'Sesion o archivo cambiado')
        fresh=w.current_state(w.pf.read(folder/'menu_estado.json'),w.pf.read(folder/'menu_sesion.json'),w.now())
        w.require((fresh['career'],fresh['checkpoint'])==(state['career'],state['checkpoint']),'Carrera o checkpoint cambiado')
        with out.open('x',encoding='utf-8') as f:json.dump(profile,f,ensure_ascii=False,indent=2)
        print('ALCANCE PERSONAL CONFIRMADO:',out,flush=True);return 0
    report=root/('alcance_inicial_'+dt.datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json')
    print('Confirma que las divisiones pertenecen a la carrera indicada, no a otra. No se toca FM.',flush=True)
    return subprocess.call([sys.executable,'-B',str(w.pf.MOTOR/'alcance_inicial.py'),str(cur),str(report),'--career',state['career'],'--profile-output',str(out),'--expected-checkpoint',state['checkpoint']],cwd=w.pf.MOTOR)


def session_valid(folder,ch):
    fresh=w.pf.read(folder/'menu_sesion.json')
    return w.challenge_valid(fresh,w.now()) and w.single_game(fresh['pid']) and w.session(fresh)==w.session(ch)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--folder',type=Path,default=w.pf.PLUGIN);p.add_argument('--personal',action='store_true',help='Beta personal supervisada: motor oficial y copias en games');p.add_argument('--personal-scope',type=Path);a=p.parse_args()
    w.require(os.name=='nt','Solo Windows');w.require((a.folder/'menu_config.json').is_file() and (a.folder/'carreras.sqlite3').is_file(),'Requiere menu WDP existente; no reinstalar')
    if a.personal:
        print('WDP BETA PERSONAL 0.1 - CANDIDATA SUPERVISADA\n1 - Registrar inicio/checkpoint o vincular resultado verificado\n2 - Confirmar divisiones con el par anual\n3 - Previa deportiva oficial (solo lectura)\n4 - Confirmar alcance inicial\n5 - Ciclo anual en copia autorizada\n0 - Salir')
        choice=input('Opcion: ').strip()
        if choice=='1':return register(a.folder)
        if choice in ('2','4'):
            if input('Confirma que las ligas masculinas seleccionadas en FM son JUGABLES (no Solo ver), y que vas a seleccionar solo esas ligas (SI): ').strip()!='SI':return 1
            return configure(a.folder) if choice=='2' else configure_initial(a.folder,a.personal_scope)
        if choice in ('3','5'):
            args=[sys.executable,'-B',str(w.pf.ROOT/'preflight_carrera.py'),'--folder',str(a.folder),'--official']
            if choice=='5':
                if input('Solo copia, nunca original. Desactiva autoguardado. Escribe PROBAR COPIA: ').strip()!='PROBAR COPIA':return 1
                args.append('--copy-trial')
            return subprocess.call(args)
        return 0
    print('WDP 1.0 candidata universal SUPERVISADA (no produccion)\n1 - Registrar carrera/guardado\n2 - Confirmar divisiones para el par anual\n3 - Preflight solo lectura\n4 - Preparar alcance inicial (sin esperar un ano)\n0 - Salir')
    choice=input('Opcion: ').strip()
    if choice=='1':return register(a.folder)
    if choice=='2':return configure(a.folder)
    if choice=='4':return configure_initial(a.folder)
    if choice=='3':return subprocess.call([sys.executable,'-B',str(w.pf.ROOT/'preflight_carrera.py'),'--folder',str(a.folder)])
    return 0
if __name__=='__main__':
    try:raise SystemExit(main())
    except (Exception,KeyboardInterrupt) as e:print('BLOQUEADO:',e);raise SystemExit(1)
