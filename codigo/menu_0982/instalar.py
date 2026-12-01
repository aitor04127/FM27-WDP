"""WDP 0.9.49 integration preview installer. Never opens or modifies FM saves."""
import argparse, csv, hashlib, json, os, shutil, sqlite3, struct, subprocess, sys, tempfile
from pathlib import Path
from contextlib import closing
from datetime import datetime
ROOT=Path(__file__).resolve().parent
DEFAULT_GAME=Path(r'C:\Program Files (x86)\Steam\steamapps\common\Football Manager 27')
DEFAULT_PROBE=Path.home()/'Downloads'/'FM27_v0.9.39_Prueba_Integracion'/'FM27_v0939'/'target_0939_readonly'/'release'/'fmlibre-probe.exe'
GA_HASH='8b5707a924a6c8cb493cd67bc620be25a456ae5dc6b6f313f3f1d4f70fdeb552'
REFS=('core/BepInEx.Core','core/BepInEx.Unity.IL2CPP','core/Il2CppInterop.Runtime','interop/Il2Cppmscorlib','interop/UnityEngine.CoreModule','interop/UnityEngine.UIElementsModule')
PAYLOAD=('automatizacion.py','registro.py','verificar_partida.py','menu_bridge.py','menu_core.py','history_export.py','motor_comparativo.py','motor_equilibrio.py','motor_inteligencia.py','MOTOR_SHA256.txt','extraer_temporada.py','extraer_calendario.py','cierre_competiciones.py','planificador.py','contrastar_previa.py','registro_previa.py','coordinador_temporada.py','registro_anual.py','puente_temporada.py','identificar_guardado.py','lectura_guardado.py','alta_carrera.py')
READ_ONLY_HASH='e43159f56e2a69dbf60dc046f82be4bf71068738a170a26f9e957ed59ee4d26c'

DLL='FM27WDPMenu.dll'

def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
 return h.hexdigest()

def verify_motor(root):
 expected={name:digest for digest,name in (line.split() for line in (root/'MOTOR_SHA256.txt').read_text().splitlines())}
 if set(expected)!={'motor_comparativo.py','motor_equilibrio.py','motor_inteligencia.py'}:raise ValueError('Motor manifest incomplete')
 for name,digest in expected.items():
  if sha(root/name)!=digest:raise ValueError('Motor modificado: '+name)

def pe_fingerprint(p):
 with p.open('rb') as f:
  if f.read(2)!=b'MZ':raise ValueError('PE invalido')
  f.seek(0x3c);off=struct.unpack('<I',f.read(4))[0]
  if off>0x10000:raise ValueError('PE invalido')
  f.seek(off)
  if f.read(4)!=b'PE\0\0':raise ValueError('PE invalido')
  f.seek(off+8);timestamp=struct.unpack('<I',f.read(4))[0]
  f.seek(off+0x50);size=struct.unpack('<I',f.read(4))[0]
 return timestamp,size

def locate_native_plugin(game):
 # Unity native plugins may be located below fm_Data/Plugins, not at game root.
 # Do not select a DLL from BepInEx, backups, or outside this installation.
 candidates=[]
 root=game/'game_plugin.dll'
 if root.is_file():candidates.append(root)
 for folder in game.iterdir():
  if folder.is_dir() and folder.name.lower().endswith('_data') and not folder.is_symlink():
   candidates.extend(p for p in folder.rglob('game_plugin.dll') if p.is_file())
 unique={p.resolve():p for p in candidates if p.resolve().is_relative_to(game.resolve())}
 if not unique:raise ValueError('No se encuentra game_plugin.dll en la raiz ni en las carpetas *_Data de FM27. Comprueba los archivos locales de Steam y envia la ruta real de la DLL.')
 if len(unique)!=1:raise ValueError('Varias DLL nativas encontradas; no se puede identificar con seguridad: '+ '; '.join(str(p) for p in unique))
 return next(iter(unique))

def require_closed():
 r=subprocess.run(['tasklist','/FI','IMAGENAME eq fm.exe','/FO','CSV','/NH'],capture_output=True,text=True,check=True,timeout=15)
 if any(row and row[0].lower()=='fm.exe' for row in csv.reader(r.stdout.splitlines())):raise ValueError('Cierra Football Manager antes de instalar.')

def preflight(game,probe,saves):
 require_closed()
 if not (game/'fm.exe').is_file():raise ValueError('No se encuentra fm.exe')
 if sha(game/'GameAssembly.dll')!=GA_HASH:raise ValueError('GameAssembly no coincide con la version probada; no se instala.')
 native=locate_native_plugin(game)
 print('DLL nativa localizada:',native)
 if pe_fingerprint(native)!=(0x6aff57a2,0x1849a000):raise ValueError('Build nativa no compatible; no se instala.')
 for ref in REFS:
  if not (game/'BepInEx'/f'{ref}.dll').is_file():raise ValueError('Falta referencia BepInEx: '+ref)
 if not probe.is_file() or probe.name.lower()!='fmlibre-probe.exe' or sha(probe)!=READ_ONLY_HASH:raise ValueError('Selecciona el ejecutable SOLO LECTURA de la prueba 0.9.39a (hash verificado). No el 0.9.40/45.')
 r=subprocess.run([str(probe),'dynamic-potential','--help'],capture_output=True,timeout=20)
 if r.returncode or b'--out' not in r.stdout+r.stderr:raise ValueError('Probe sin el comando de lectura esperado.')
 if not saves.is_dir():raise ValueError('No existe la carpeta de partidas.')
 if not shutil.which('dotnet'):raise ValueError('No se encuentra el SDK dotnet.')
 verify_motor(ROOT)

def copy_database(src,dst):
 if not src.is_file():raise ValueError('Base de datos no encontrada')
 with closing(sqlite3.connect(src.resolve().as_uri()+'?mode=ro',uri=True)) as a, closing(sqlite3.connect(dst)) as b:
  if a.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('Base de datos danada; no reemplazar')
  required={'career','checkpoint','history','preview','observed_file'}
  if not required<=set(r[0] for r in a.execute("SELECT name FROM sqlite_master WHERE type='table'")):raise ValueError('Esquema de historial no compatible')
  a.backup(b)
  if b.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('Copia de base de datos invalida')

def stage_payload(stage,root,previous,dll,probe,saves,python):
 verify_motor(root)
 if not dll.is_file() or dll.stat().st_size==0:raise ValueError('Compilacion sin DLL')
 if not (previous/'carreras.sqlite3').is_file() or not (previous/'indices_historial.json').is_file():raise ValueError('Se requiere la instalacion anterior con registro y referencias; no se incluyen datos de ensayo.')
 stage.mkdir(parents=True,exist_ok=False)
 for name in PAYLOAD:shutil.copy2(root/name,stage/name)
 copy_database(previous/'carreras.sqlite3',stage/'carreras.sqlite3')
 shutil.copy2(previous/'indices_historial.json',stage/'indices_historial.json')
 for name in ('beta_propuestas.sqlite3','beta_anual.sqlite3'):
  if (previous/name).exists():
   with closing(sqlite3.connect((previous/name).resolve().as_uri()+'?mode=ro',uri=True)) as src,closing(sqlite3.connect(stage/name)) as dst:src.backup(dst)
 shutil.copy2(dll,stage/DLL)
 shutil.copy2(probe,stage/'fmlibre-probe.exe')
 # Relative probe path is resolved to the final install folder, not the staging folder.
 config=dict(python=str(python.resolve()),saves=str(saves.resolve()),probe=str((previous/'fmlibre-probe.exe').resolve()))
 (stage/'menu_config.json').write_text(json.dumps(config,ensure_ascii=False,indent=2),encoding='utf-8')
 (stage/'version.txt').write_text('0.9.49\nPREVIEW_READ_ONLY\n',encoding='utf-8')
 verify_motor(stage)

def commit(stage,dest,backup):
 if backup.exists():raise ValueError('Backup path already exists')
 backup.parent.mkdir(parents=True,exist_ok=True)
 dest.parent.mkdir(parents=True,exist_ok=True)
 moved=False
 try:
  if dest.exists():dest.rename(backup);moved=True
  stage.rename(dest)
 except BaseException:
  if moved and not dest.exists():backup.rename(dest)
  raise
 return moved

def commit_integrated(stage,dest,backup,legacy,legacy_backup):
 # Move the old diagnostic folder outside plugins so there is only one renderer.
 # Preserve its files and restore it if installing the new menu fails.
 moved_legacy=False
 if legacy.exists():
  if legacy_backup.exists():raise ValueError('Legacy backup already exists')
  legacy_backup.parent.mkdir(parents=True,exist_ok=True)
  legacy.rename(legacy_backup);moved_legacy=True
 try:return commit(stage,dest,backup)
 except BaseException:
  if moved_legacy:legacy_backup.rename(legacy)
  raise

def default_probe(dest,cfg):
 # Prefer the self-contained copy from the existing installation; no old ZIP required.
 choices=[dest/'fmlibre-probe.exe']
 if cfg.get('probe'):choices.append(Path(cfg['probe']))
 for candidate in choices:
  if candidate.is_file() and candidate.name.lower()=='fmlibre-probe.exe' and sha(candidate)==READ_ONLY_HASH:return candidate
 return DEFAULT_PROBE

def ask(label,default):
 answer=input(f'{label} [{default}]: ').strip().strip('"')
 return Path(answer or default).expanduser().resolve()

def main():
 if os.name!='nt':raise ValueError('Este instalador requiere Windows.')
 print('WDP 0.9.49 | PREVIA DE INTEGRACION | SOLO LECTURA')
 game=ask('Carpeta FM27 (Enter para la habitual)',DEFAULT_GAME)
 dest=game/'BepInEx'/'plugins'/'FM27WDPMenu'
 backups=game/'BepInEx'/'WDP-backups'
 default_saves=Path.home()/'Documents'/'Sports Interactive'/'Football Manager 27'/'games'
 # Reuse prior settings if available; user can still override.
 cfg={}
 if (dest/'menu_config.json').is_file():cfg=json.loads((dest/'menu_config.json').read_text(encoding='utf-8-sig'))
 saves=ask('Carpeta de partidas .fm',Path(cfg.get('saves',default_saves)))
 probe=ask('Ejecutable SOLO LECTURA (Enter para reutilizar el instalado)',default_probe(dest,cfg))
 if sys.version_info<(3,12):raise ValueError('Se requiere Python 3.12 o posterior. Usa el lanzador py con la version instalada.')
 try:
  import fmsave
  from importlib.metadata import version
  if version('fmsave')!='0.14.10':raise ValueError('Version fmsave diferente')
 except (ImportError,ValueError) as e:
  raise ValueError('Instala la dependencia con PREPARAR_DEPENDENCIAS.cmd y vuelve a ejecutar INSTALAR.cmd') from e
 preflight(game,probe,saves)
 print('BETA SOLO LECTURA: conserva la base anterior, conecta las previas y el historial. No modifica FM, Jonukas, Heffem ni archivos .fm.')
 if input('Escribe INSTALAR: ').strip()!='INSTALAR':print('Cancelado.');return
 stamp=datetime.now().strftime('%Y%m%d_%H%M%S_%f')
 log=ROOT/'instalacion_0949.log'
 with tempfile.TemporaryDirectory(prefix='wdp-build-') as tmp:
  build=Path(tmp);shutil.copy2(ROOT/'Menu.cs',build/'Menu.cs');shutil.copy2(ROOT/'Menu.csproj',build/'Menu.csproj');shutil.copy2(ROOT/'History.cs',build/'History.cs')
  with log.open('w',encoding='utf-8') as f:
   proc=subprocess.run(['dotnet','build',str(build/'Menu.csproj'),'-c','Release',f'-p:GameDir={game}'],stdout=f,stderr=subprocess.STDOUT,timeout=600)
  if proc.returncode:raise ValueError('Compilacion fallida. No se ha instalado nada. Envia instalacion_0949.log.')
  require_closed()
  stage=game/'BepInEx'/('WDP-stage-'+stamp)
  try:
   stage_payload(stage,ROOT,dest,build/'bin'/'Release'/'net6.0'/DLL,probe,saves,Path(sys.executable))
   require_closed()
   moved=commit_integrated(stage,dest,backups/('menu-'+stamp),game/'BepInEx'/'plugins'/'FM27DynamicPotentialDiagnostic',backups/('diagnostic-'+stamp))
  finally:
   if stage.exists():shutil.rmtree(stage)
 print('Instalacion completada:',dest)
 if moved:print('Copia anterior:',backups/('menu-'+stamp))
 print('Abre FM27, carga una copia de prueba conocida y pulsa la pequena pestana WDP a la izquierda. No hay escrituras automaticas.')

if __name__=='__main__':
 try:main()
 except Exception as e:print('ERROR:',e);sys.exit(1)
