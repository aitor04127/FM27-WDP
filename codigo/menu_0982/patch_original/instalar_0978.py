"""Install or restore only the WDP read-only companion, with exact source verification."""
import argparse,csv,hashlib,os,shutil,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
DEFAULT=Path(r'C:\Program Files (x86)\Steam\steamapps\common\Football Manager 27')
ORIGINAL='394a7e0eaad4eef4400615f29643db74a5888c008d43faa68a9a2fb7a3ae5b1d'
ADAPTER='0ee9d6feff31a55c23c6b419f37e7a50b32014f1be073aa9896c9c1478ad8c46'
IDENTITY='fc09e3f4d5e6c5c625e776df2c238e9785852b95cea6f77e81aeea428be9582e'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def closed():
    if os.name!='nt':raise ValueError('Solo Windows')
    r=subprocess.run(['tasklist','/FI','IMAGENAME eq fm.exe','/FO','CSV','/NH'],capture_output=True,text=True,check=True,timeout=15)
    if any(row and row[0].lower()=='fm.exe' for row in csv.reader(r.stdout.splitlines())):raise ValueError('Cierra FM27 sin guardar antes de instalar')
def replace(src,dst):
    with tempfile.NamedTemporaryFile(dir=dst.parent,delete=False) as f:tmp=Path(f.name);f.write(src.read_bytes())
    try:os.replace(tmp,dst)
    finally:tmp.unlink(missing_ok=True)
def install(game,restore=False):
    folder=game/'BepInEx'/'plugins'/'FM27WDPMenu';bridge=folder/'menu_bridge.py';helper=folder/'wdp_read_guard_0978.py';backup=game/'BepInEx'/'WDP-backups'/'bridge-0978-original.py'
    if not (game/'fm.exe').is_file() or sha(folder/'wdp_menu_adapter.py')!=ADAPTER or sha(folder/'identificar_guardado.py')!=IDENTITY:raise ValueError('Instalacion distinta a la 0.9.69 diagnosticada')
    if restore:
        if sha(bridge)!=sha(ROOT/'menu_bridge.py') or sha(backup)!=ORIGINAL:raise ValueError('Puente o respaldo no coincide')
        replace(backup,bridge);print('Puente original restaurado. Respaldo conservado.');return
    if sha(bridge)==sha(ROOT/'menu_bridge.py') and sha(helper)==sha(ROOT/helper.name):print('Parche ya instalado.');return
    if sha(bridge)!=ORIGINAL:raise ValueError('Puente original no coincide; no se modifica')
    if helper.exists() and sha(helper)!=sha(ROOT/helper.name):raise ValueError('Helper existente distinto; no se modifica')
    if backup.exists():
        if sha(backup)!=ORIGINAL:raise ValueError('Respaldo existente distinto')
    else:
        backup.parent.mkdir(parents=True,exist_ok=True)
        with backup.open('xb') as f:f.write(bridge.read_bytes())
    replace(ROOT/helper.name,helper);replace(ROOT/bridge.name,bridge)
    print('WDP 0.9.78: lector actualizado. DLL, partidas, escritor y bases de datos intactos.')
def main():
    p=argparse.ArgumentParser();p.add_argument('--game',type=Path);p.add_argument('--restore',action='store_true');a=p.parse_args();closed();game=a.game or DEFAULT
    if not (game/'fm.exe').is_file():game=Path(input('Ruta de FM27: ').strip().strip('"'))
    install(game,a.restore)
if __name__=='__main__':main()
