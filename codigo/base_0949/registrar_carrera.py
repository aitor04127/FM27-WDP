"""Interactive explicit registration. Run only on a loaded, saved game. No FM writes."""
import json,subprocess
from pathlib import Path
from contextlib import closing
from instalar import DEFAULT_GAME,ask
from registro import connect

def main():
 game=ask('Carpeta FM27',DEFAULT_GAME)
 folder=game/'BepInEx'/'plugins'/'FM27WDPMenu'
 if (folder/'version.txt').read_text(encoding='utf-8').splitlines()[0]!='0.9.48':raise ValueError('Instala primero la beta 0.9.48')
 cfg=json.loads((folder/'menu_config.json').read_text(encoding='utf-8-sig'))
 save=Path(input('Arrastra el guardado que acabas de cargar: ').strip().strip('"')).resolve()
 with closing(connect(folder/'carreras.sqlite3')) as c:
  rows=c.execute('SELECT c.sha,c.name,c.date,r.label FROM checkpoint c JOIN career r ON c.career=r.id ORDER BY c.date DESC,c.name').fetchall()
  print('0 - Nueva carrera (sin historial heredado)')
  for i,r in enumerate(rows,1):print(f"{i} - {r['label']} | {r['date']} | {r['name']} | {r['sha'][:12]}")
  n=int(input('Selecciona 0 o el guardado padre real de esta carrera: '))
  if n<0 or n>len(rows):raise ValueError('Seleccion invalida')
  args=['--new',input('Nombre de la nueva carrera: ').strip()] if n==0 else ['--parent',rows[n-1]['sha']]
 result=subprocess.run([cfg['python'],str(folder/'alta_carrera.py'),'--folder',str(folder),'--save',str(save),*args]);return result.returncode
if __name__=='__main__':
 try:raise SystemExit(main())
 except Exception as e:print('ERROR:',e);raise SystemExit(1)
