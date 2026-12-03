"""Install/restore the candidate READ-ONLY menu over an existing 0.9.49 installation.
Only the existing menu DLL is replaced. Historical bridge, databases and saves stay in place.
A durable backup and isolated payload precede the atomic DLL switch.
"""
import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from uuid import uuid4
import preparar_menu_beta as stage

DLL='FM27WDPMenu.dll'
PAYLOAD='wdp1_candidate'
BACKUP='menu-1_0-candidate'


def require(ok, message):
    if not ok: raise ValueError(message)


def plain(p):
    # Reject symlinks/junctions for all existing components, including parents.
    for q in (p, *p.parents):
        if q.exists() or q.is_symlink():
            info=q.lstat()
            require(not q.is_symlink() and not (getattr(info,'st_file_attributes',0)&0x400),f'Ruta enlazada no admitida: {q}')
    return p


def expected_files():
    paths={f'{PAYLOAD}/{sub}/{n}.py':src/(n+'.py') for src,sub,names in ((stage.MENU,'menu',stage.MENU_FILES),(stage.ENGINE,'engine',stage.ENGINE_FILES)) for n in names}
    paths.update({f'{PAYLOAD}/menu/{n}.py':stage.ROOT/(n+'.py') for n in stage.RESIDENT_ROOT_FILES})
    for src,sub in ((stage.MENU,'menu'),(stage.ENGINE,'engine')):
        paths[f'{PAYLOAD}/{sub}/MOTOR_SHA256.txt']=src/'MOTOR_SHA256.txt'
    for n in ('escritura.json','recarga.json'):
        paths[f'{PAYLOAD}/menu/evidencia_0982/{n}']=stage.MENU/'evidencia_0982'/n
    return paths


def verify_stage(folder,*,with_native=False):
    plain(folder)
    m=json.loads(plain(folder/'manifest.json').read_text(encoding='utf-8'))
    require(m.get('status')=='MENU_CANDIDATE_STAGED_NOT_INSTALLED' and m.get('write_authorized') is False and m.get('game_writes')==0 and m.get('installation_performed') is False,'Manifiesto no valido')
    sources=expected_files(); expected=set(sources)|{DLL,'build.log'}
    if with_native:expected|={PAYLOAD+'/native/wdp-annual-preflight-readonly.exe',PAYLOAD+'/native/readonly_manifest.json'}
    require(set(m['files'])==expected,'Contenido inesperado en candidato')
    actual=set()
    for p in folder.rglob('*'):
        plain(p)
        if p.is_file(): actual.add(p.relative_to(folder).as_posix())
    require(actual==expected|{'manifest.json'},'Archivos inesperados o ausentes')
    for n,h in m['files'].items():
        require(stage.sha(folder/n)==h,'Hash candidato incorrecto: '+n)
    for n,p in sources.items():
        require(stage.sha(p)==m['files'][n],'Fuente distinta del repositorio: '+n)
    require((folder/DLL).stat().st_size>0,'DLL vacia')
    if with_native:
        native=folder/PAYLOAD/'native';exe=native/'wdp-annual-preflight-readonly.exe'
        receipt=json.loads((native/'readonly_manifest.json').read_text(encoding='utf-8'))
        require(exe.stat().st_size>0 and receipt==dict(schema=1,scope='READ_ONLY_NO_TRIAL_FEATURES',sha256=m['files'][PAYLOAD+'/native/wdp-annual-preflight-readonly.exe']),'Manifiesto nativo incompatible')
    return m['files']


def durable_copy(src,dst):
    with src.open('rb') as a,dst.open('xb') as b:
        shutil.copyfileobj(a,b);b.flush();os.fsync(b.fileno())


def atomic_copy(src,dst):
    tmp=dst.parent/('.wdp-'+uuid4().hex+'.tmp')
    try:
        durable_copy(src,tmp);os.replace(tmp,dst)
    finally:tmp.unlink(missing_ok=True)


def record(path,obj):
    with path.open('x',encoding='utf-8') as f:
        json.dump(obj,f,indent=2);f.flush();os.fsync(f.fileno())


def locations(game):
    plugin=plain(game/'BepInEx'/'plugins'/'FM27WDPMenu')
    backup=plain(game/'BepInEx'/'WDP-backups'/BACKUP)
    require(plugin.is_dir(),'Instalacion anterior no encontrada')
    return plugin,backup


def install(game,folder,closed):
    plugin,backup=locations(game);dll=plain(plugin/DLL);payload=plain(plugin/PAYLOAD)
    hashes=verify_stage(folder)
    require(dll.is_file() and (plugin/'version.txt').read_text(encoding='utf-8-sig').splitlines()[0]=='0.9.49','Se requiere menu anterior 0.9.49')
    require(not backup.exists() and not payload.exists(),'Ya existe respaldo o candidato; no sobrescribir. Usa RESTAURAR o revisa el respaldo.')
    for n in ('menu_config.json','carreras.sqlite3','menu_bridge.py'):
        require(plain(plugin/n).is_file(),'Falta '+n)
    old=stage.sha(dll);new=hashes[DLL];require(old!=new,'DLL ya instalada')
    closed()
    backup.mkdir(parents=True,exist_ok=False)
    durable_copy(dll,backup/DLL)
    require(stage.sha(backup/DLL)==old,'Respaldo incorrecto')
    candidate=backup/'candidate.dll'
    durable_copy(folder/DLL,candidate)
    require(stage.sha(candidate)==new,'DLL candidata cambio durante la copia')
    # The receipt is written before any modification of the plugin.
    receipt=dict(schema=1,old_sha=old,new_sha=new,files=hashes,game=str(game),status='PREPARED',write_authorized=False,game_writes=0)
    record(backup/'transaction.json',receipt)
    # Copy to a non-plugin directory first. If interrupted before the DLL switch,
    # the original still runs; recovery can verify the receipt and old hash.
    temp=backup/'payload_stage'
    shutil.copytree(folder/PAYLOAD,temp)
    for n,h in hashes.items():
        if n.startswith(PAYLOAD+'/'):require(stage.sha(temp/n.split('/',1)[1])==h,'Copia de payload incorrecta')
    closed();require(stage.sha(dll)==old and not payload.exists(),'Instalacion cambio durante preparacion')
    os.rename(temp,payload)
    closed();require(stage.sha(dll)==old,'DLL cambio antes de activar')
    require(stage.sha(candidate)==new,'DLL candidata alterada')
    atomic_copy(candidate,dll)
    require(stage.sha(dll)==new,'DLL instalada no coincide; restaura con el respaldo')
    return dict(status='MENU_CANDIDATE_INSTALLED_READ_ONLY',backup=str(backup),write_authorized=False,game_writes=0)


def restore(game,closed):
    plugin,backup=locations(game);dll=plain(plugin/DLL)
    r=json.loads(plain(backup/'transaction.json').read_text(encoding='utf-8'))
    require(r.get('schema')==1 and r.get('game')==str(game) and r.get('status')=='PREPARED','Respaldo ajeno o invalido')
    old,new=r['old_sha'],r['new_sha'];original=plain(backup/DLL)
    require(stage.sha(original)==old,'Respaldo alterado')
    closed();current=stage.sha(dll)
    require(current in (old,new),'DLL desconocida: no sobrescribir')
    if current==new:atomic_copy(original,dll)
    require(stage.sha(dll)==old,'Restauracion no verificada')
    # Keep isolated payload and receipt for diagnosis. The old DLL does not load it.
    return dict(status='MENU_ORIGINAL_RESTORED',backup=str(backup),candidate_payload_retained=True,write_authorized=False,game_writes=0)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--game',type=Path,default=stage.DEFAULT);p.add_argument('--restore',action='store_true');a=p.parse_args()
    require(os.name=='nt','Solo Windows');game=plain(a.game.absolute());plugin,_=locations(game)
    spec=importlib.util.spec_from_file_location('legacy',stage.ROOT/'codigo/base_0949/instalar.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    m.require_closed()
    if a.restore:
        if input('Escribe RESTAURAR MENU: ').strip()!='RESTAURAR MENU':return 0
        result=restore(game,m.require_closed)
    else:
        cfg=json.loads(plain(plugin/'menu_config.json').read_text(encoding='utf-8-sig'))
        saves=Path(cfg['saves']).resolve();m.preflight(game,Path(cfg['probe']),saves)
        require(not saves.is_relative_to(game),'Ruta de partidas inesperada dentro de FM')
        folder=Path(tempfile.gettempdir())/('WDP_menu_'+uuid4().hex)
        subprocess.run([sys.executable,'-B',str(stage.ROOT/'preparar_menu_beta.py'),'--game',str(game),'--output',str(folder)],check=True)
        print('Paquete:',folder);verify_stage(folder)
        if input('Escribe INSTALAR MENU para sustituir solo la DLL del menu: ').strip()!='INSTALAR MENU':return 0
        result=install(game,folder,m.require_closed)
    print(json.dumps(result,indent=2));return 0

if __name__=='__main__':
    try:raise SystemExit(main())
    except (OSError,ValueError,KeyError,subprocess.SubprocessError) as e:print('BLOQUEADO:',e);raise SystemExit(1)
