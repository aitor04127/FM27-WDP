"""Reversible patch for installed v0.9.49. Does not touch FM saves, DLL or databases."""
import argparse, csv, hashlib, json, os, shutil, subprocess, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
STABLE='2d6507a08e6abc3193c845b0412969ea1c0c1a488cf622bfc35f37a734f72c7e'
DEFAULT=Path(r'C:\Program Files (x86)\Steam\steamapps\common\Football Manager 27')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def closed():
    if os.name!='nt':raise ValueError('Instalador solo Windows')
    r=subprocess.run(['tasklist','/FI','IMAGENAME eq fm.exe','/FO','CSV','/NH'],capture_output=True,text=True,check=True,timeout=15)
    if any(row and row[0].lower()=='fm.exe' for row in csv.reader(r.stdout.splitlines())):raise ValueError('Cierra FM27 primero')
def install(game):
    folder=game/'BepInEx'/'plugins'/'FM27WDPMenu';bridge=folder/'menu_bridge.py';engine=folder/'wdp0969_engine';adapter=folder/'wdp_menu_adapter.py';backup=game/'BepInEx'/'WDP-backups'/'bridge-0969-original.py'
    if not (game/'fm.exe').is_file() or not (folder/'FM27WDPMenu.dll').is_file() or not (folder/'version.txt').read_text().splitlines()[0]=='0.9.49' or sha(bridge)!=STABLE:raise ValueError('Se requiere instalacion estable 0.9.49 exacta')
    if any(p.exists() for p in (engine,adapter,backup)):raise ValueError('Hay una instalacion o copia previa; no se sobrescribe')
    cfg=json.loads((folder/'menu_config.json').read_text(encoding='utf-8-sig'));py=Path(cfg['python'])
    if not py.is_file():raise ValueError('Python configurado no existe')
    subprocess.run([str(py),'-c','import fmsave'],check=True,timeout=30)
    for line in (ROOT/'MOTOR_SHA256.txt').read_text().splitlines():
        h,n=line.split()
        if sha(ROOT/n)!=h or sha(folder/n)!=h:raise ValueError('Motor alterado: '+n)
    backup.parent.mkdir(parents=True,exist_ok=True)
    with backup.open('xb') as f:f.write(bridge.read_bytes())
    try:
        engine.mkdir()
        for p in ROOT.glob('*.py'):
            if not p.name.startswith('test_') and p.name!='instalar_integracion.py':shutil.copy2(p,engine/p.name)
        shutil.copy2(ROOT/'MOTOR_SHA256.txt',engine/'MOTOR_SHA256.txt')
        shutil.copy2(ROOT/'menu_patch'/'wdp_menu_adapter.py',adapter)
        tmp=folder/'menu_bridge_0969.tmp';shutil.copy2(ROOT/'menu_patch'/'menu_bridge.py',tmp);os.replace(tmp,bridge)
    except BaseException:
        shutil.copy2(backup,bridge);shutil.rmtree(engine,ignore_errors=True);adapter.unlink(missing_ok=True);(folder/'menu_bridge_0969.tmp').unlink(missing_ok=True);backup.unlink(missing_ok=True);raise
    print('Integracion instalada. DLL, lector, bases y guardados intactos. Copia:',backup)
def restore(game):
    folder=game/'BepInEx'/'plugins'/'FM27WDPMenu';backup=game/'BepInEx'/'WDP-backups'/'bridge-0969-original.py';bridge=folder/'menu_bridge.py'
    if sha(backup)!=STABLE or sha(bridge)!=sha(ROOT/'menu_patch'/'menu_bridge.py'):raise ValueError('Puente o copia no coinciden; no se sobrescribe')
    tmp=folder/'menu_bridge_restore.tmp';shutil.copy2(backup,tmp);os.replace(tmp,bridge)
    print('Puente 0.9.49 restaurado. Los archivos auxiliares y la copia se conservan.')
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--restore',action='store_true');p.add_argument('--game',type=Path);a=p.parse_args();closed();game=a.game or DEFAULT
    if not (game/'fm.exe').is_file():game=Path(input('Ruta de instalacion FM27 (sin comillas): ').strip().strip('"'))
    (restore if a.restore else install)(game)
if __name__=='__main__':main()
