"""Reversible upgrade of an installed WDP 1.0 READ-ONLY candidate.
No writer is staged, no database or saved game is opened or changed.
A complete backup and receipt precede any rename. Incomplete upgrades block
further changes until restored. Requires FM27 closed throughout.
"""
import argparse,json,os,subprocess,sys,tempfile
from pathlib import Path,PurePosixPath
from contextlib import contextmanager
from uuid import uuid4
import instalar_menu_beta as old
import preparar_menu_beta as stage

DLL=old.DLL;PAYLOAD=old.PAYLOAD
require=old.require;plain=old.plain
FLAGS=dict(write_authorized=False,game_writes=0)


def expected_payload(files):
    require(isinstance(files,dict),'Manifiesto de archivos invalido')
    out={}
    for key,h in files.items():
        require(isinstance(key,str) and '\\' not in key and ':' not in key and isinstance(h,str) and len(h)==64 and all(c in '0123456789abcdef' for c in h),'Ruta o hash invalido')
        p=PurePosixPath(key);require(not p.is_absolute() and '..' not in p.parts and key==p.as_posix(),'Ruta no segura')
        if key in (DLL,'build.log'):continue
        require(len(p.parts)>=3 and p.parts[0]==PAYLOAD and p.parts[1] in ('menu','engine','native'),'Contenido ajeno al menu')
        out[PurePosixPath(*p.parts[1:]).as_posix()]=h
    require('menu/menu_bridge.py' in out and 'engine/integrado_0969.py' in out and DLL in files,'Manifiesto incompleto')
    return out


def tree_matches(path,files):
    """All manifest files must match. Only generated __pycache__ files may be extra."""
    expected=expected_payload(files);plain(path)
    if not path.is_dir():return False
    actual={}
    for p in path.rglob('*'):
        plain(p)
        if p.is_file():
            name=p.relative_to(path).as_posix()
            if '__pycache__' in p.relative_to(path).parts and p.suffix=='.pyc' and name not in expected:continue
            actual[name]=stage.sha(p)
    return actual==expected


def copy_tree(src,dst):
    plain(src);plain(dst);dst.mkdir(exist_ok=False)
    for p in src.rglob('*'):
        plain(p);q=dst/p.relative_to(src)
        if p.is_dir():q.mkdir(exist_ok=True)
        elif p.is_file():q.parent.mkdir(parents=True,exist_ok=True);old.durable_copy(p,q)
        else:raise ValueError('Entrada no regular')


def paths(game):
    plugin,initial=old.locations(game);root=plain(initial.parent/'menu-1_0-updates')
    return plugin,initial,root



@contextmanager
def exclusive_operation(game):
    # OS file lock is released on process exit, unlike a persistent lock marker.
    _,initial,_=paths(game);lock=plain(initial.parent/'menu-1_0-update.lock')
    lock.parent.mkdir(parents=True,exist_ok=True)
    with lock.open('a+b') as f:
        f.seek(0,os.SEEK_END)
        if f.tell()==0:f.write(b'0');f.flush();os.fsync(f.fileno())
        f.seek(0)
        if os.name=='nt':
            import msvcrt
            msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            try:yield
            finally:f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
        else:
            import fcntl
            fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
            try:yield
            finally:fcntl.flock(f.fileno(),fcntl.LOCK_UN)


def read_receipt(path,game):
    r=json.loads(plain(path/'transaction.json').read_text(encoding='utf-8'))
    require(r.get('schema')==1 and r.get('game')==str(game) and r.get('status')=='PREPARED' and r.get('write_authorized') is False and r.get('game_writes')==0,'Transaccion ajena')
    return r


def updates(root,game):
    if not root.exists():return []
    out=[]
    for p in sorted(root.iterdir()):
        plain(p);require(p.is_dir(),'Entrada inesperada en respaldos')
        # A partial copy before the receipt cannot have changed the installation.
        if not (p/'transaction.json').exists():continue
        r=read_receipt(p,game);require(r.get('kind')=='MENU_READONLY_UPGRADE','Respaldo ajeno')
        def marker(name,status):
            q=plain(p/name)
            if not q.exists():return False
            require(json.loads(q.read_text(encoding='utf-8'))==dict(status=status,**FLAGS),'Marcador de transaccion incompatible: '+str(q))
            return True
        out.append((p,r,marker('complete.json','MENU_UPGRADE_INSTALLED_READ_ONLY'),marker('restored.json','MENU_UPGRADE_RESTORED')))
    return out


def active_candidate(game):
    plugin,initial,root=paths(game);dll=plain(plugin/DLL);payload=plain(plugin/PAYLOAD)
    require(dll.is_file() and payload.is_dir(),'No hay candidato instalado')
    r=read_receipt(initial,game);require(r['files'][DLL]==r['new_sha'] and stage.sha(plain(initial/DLL))==r['old_sha'] and stage.sha(plain(initial/'candidate.dll'))==r['new_sha'],'Respaldo inicial incompatible')
    records=updates(root,game)
    require(not any(not complete and not restored for _,_,complete,restored in records),'Actualizacion pendiente: restaura antes de continuar')
    possible=[(initial,r)]+[(p,x) for p,x,complete,restored in records if complete and not restored]
    h=stage.sha(dll);matches=[]
    for path,x in possible:
        require(x['files'][DLL]==x['new_sha'],'Recibo inconsistente')
        if h==x['new_sha'] and tree_matches(payload,x['files']):matches.append((path,x))
    require(len(matches)==1,'Instalacion activa desconocida o ambigua')
    return matches[0]


def restore_transaction(game,txn,closed):
    plugin,_,root=paths(game);require(txn.parent==root,'Ruta de restauracion ajena');plain(txn)
    r=read_receipt(txn,game);require(r.get('kind')=='MENU_READONLY_UPGRADE','Respaldo ajeno')
    dll=plain(plugin/DLL);payload=plain(plugin/PAYLOAD);previous=plain(txn/'previous_payload');previous_dll=plain(txn/'previous.dll')
    require(stage.sha(previous_dll)==r['old_sha'] and tree_matches(previous,r['old_files']),'Respaldo anterior alterado')
    closed();current=stage.sha(dll);require(current in (r['old_sha'],r['new_sha']),'DLL activa desconocida')
    if payload.exists():
        is_old=tree_matches(payload,r['old_files']);is_new=tree_matches(payload,r['files'])
        require(is_old or is_new,'Payload activo desconocido')
    else:is_old=False
    if not is_old:
        recovered=txn/('recover_'+uuid4().hex);copy_tree(previous,recovered);require(tree_matches(recovered,r['old_files']),'Copia de restauracion incorrecta')
        closed()
        if payload.exists():os.rename(payload,txn/('retained_'+uuid4().hex))
        closed();os.rename(recovered,payload)
    closed();require(stage.sha(dll) in (r['old_sha'],r['new_sha']),'DLL cambio durante restauracion')
    if stage.sha(dll)!=r['old_sha']:old.atomic_copy(previous_dll,dll)
    require(stage.sha(dll)==r['old_sha'] and tree_matches(payload,r['old_files']),'Restauracion no verificada')
    if not (txn/'restored.json').exists():old.record(txn/'restored.json',dict(status='MENU_UPGRADE_RESTORED',**FLAGS))
    return dict(status='MENU_UPGRADE_RESTORED',backup=str(txn),**FLAGS)


def upgrade(game,folder,closed):
    with exclusive_operation(game):return _upgrade_locked(game,folder,closed)

def _upgrade_locked(game,folder,closed):
    plugin,_,root=paths(game);dll=plain(plugin/DLL);payload=plain(plugin/PAYLOAD)
    hashes=old.verify_stage(folder,with_native=True);_,active=active_candidate(game)
    require(active['new_sha']!=hashes[DLL] or expected_payload(active['files'])!=expected_payload(hashes),'Candidato ya instalado')
    closed();root.mkdir(parents=True,exist_ok=True);txn=root/uuid4().hex;txn.mkdir()
    old.durable_copy(dll,txn/'previous.dll');copy_tree(payload,txn/'previous_payload')
    old.durable_copy(folder/DLL,txn/'candidate.dll');copy_tree(folder/PAYLOAD,txn/'new_payload')
    require(stage.sha(txn/'previous.dll')==active['new_sha'] and tree_matches(txn/'previous_payload',active['files']),'Respaldo incorrecto')
    require(stage.sha(txn/'candidate.dll')==hashes[DLL] and tree_matches(txn/'new_payload',hashes),'Candidato incorrecto')
    r=dict(schema=1,kind='MENU_READONLY_UPGRADE',status='PREPARED',game=str(game),old_sha=active['new_sha'],old_files=active['files'],new_sha=hashes[DLL],files=hashes,**FLAGS)
    old.record(txn/'transaction.json',r)
    try:
        closed();require(stage.sha(dll)==r['old_sha'] and tree_matches(payload,r['old_files']),'Instalacion cambio durante preparacion')
        os.rename(payload,txn/'displaced_payload');closed();os.rename(txn/'new_payload',payload)
        closed();require(stage.sha(dll)==r['old_sha'] and tree_matches(payload,hashes),'Instalacion cambio durante activacion')
        old.atomic_copy(txn/'candidate.dll',dll)
        require(stage.sha(dll)==r['new_sha'] and tree_matches(payload,hashes),'Activacion no verificada')
        old.record(txn/'complete.json',dict(status='MENU_UPGRADE_INSTALLED_READ_ONLY',**FLAGS))
    except BaseException:
        # Do not retry activation. Attempt rollback only while FM stays closed.
        try:restore_transaction(game,txn,closed)
        except Exception as exc:print('RECUPERACION PENDIENTE: NO abras FM. Ejecuta RESTAURAR_ACTUALIZACION_MENU.cmd. Respaldo:',txn,exc,flush=True)
        raise
    return dict(status='MENU_UPGRADE_INSTALLED_READ_ONLY',backup=str(txn),native_preflight_installed=True,**FLAGS)


def restore_latest(game,closed):
    with exclusive_operation(game):return _restore_locked(game,closed)

def _restore_locked(game,closed):
    _,initial,root=paths(game);records=updates(root,game)
    pending=[p for p,_,complete,restored in records if not complete and not restored]
    require(len(pending)<=1,'Varias transacciones pendientes; revision manual')
    if pending:return restore_transaction(game,pending[0],closed)
    active,_=active_candidate(game);require(active!=initial,'No hay actualizacion que restaurar; conserva menu actual')
    return restore_transaction(game,active,closed)


def main():
    import importlib.util
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--game',type=Path,default=stage.DEFAULT);p.add_argument('--restore',action='store_true');p.add_argument('--observe-save-events',action='store_true');a=p.parse_args()
    require(not (a.restore and a.observe_save_events),'Opciones incompatibles')
    require(os.name=='nt','Solo Windows');game=plain(a.game.absolute());plugin,_,_=paths(game)
    spec=importlib.util.spec_from_file_location('legacy',stage.ROOT/'codigo/base_0949/instalar.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);m.require_closed()
    if a.restore:
        if input('Escribe RESTAURAR ACTUALIZACION: ').strip()!='RESTAURAR ACTUALIZACION':return 0
        result=restore_latest(game,m.require_closed)
    else:
        active_candidate(game)
        cfg=json.loads(plain(plugin/'menu_config.json').read_text(encoding='utf-8-sig'));saves=Path(cfg['saves']).resolve();m.preflight(game,Path(cfg['probe']),saves)
        require(not saves.is_relative_to(game),'Ruta de partidas dentro de FM')
        folder=Path(tempfile.gettempdir())/('WDP_menu_update_'+uuid4().hex)
        subprocess.run([sys.executable,'-B',str(stage.ROOT/'preparar_menu_beta.py'),'--game',str(game),'--output',str(folder),'--with-native'],check=True)
        old.verify_stage(folder,with_native=True)
        if input('Escribe ACTUALIZAR MENU para instalar menu y preflight de solo lectura: ').strip()!='ACTUALIZAR MENU':return 0
        result=upgrade(game,folder,m.require_closed)
        if a.observe_save_events:
            m.require_closed()
            marker=plain(plugin/'wdp_observar_guardados.flag')
            text='DIAGNOSTIC_ONLY:'+stage.sha(plain(plugin/DLL))+'\n'
            with tempfile.TemporaryDirectory(prefix='wdp_observer_opt_in_') as td:
                src=Path(td)/'marker';src.write_text(text,encoding='utf-8')
                old.atomic_copy(src,marker)
            result['save_event_observer_opt_in']=True
    print(json.dumps(result,indent=2));return 0
if __name__=='__main__':
    try:raise SystemExit(main())
    except (OSError,ValueError,KeyError,subprocess.SubprocessError) as e:print('BLOQUEADO:',e);raise SystemExit(1)
