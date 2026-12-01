"""Import a fresh read-only preview into a COPY of the career registry.
Does not write history, does not authorize game writes. Explicit ancestor required.
"""
import argparse,hashlib,json,sqlite3
from pathlib import Path
from extraer_temporada import sha,verify_motor

def canonical(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
def digest(x):return hashlib.sha256(x.encode()).hexdigest()
def archive(c,baseline,current,report,proposal):
 c.row_factory=sqlite3.Row;c.execute('PRAGMA foreign_keys=ON')
 if report['baseline']!=baseline or report['checkpoint']!=current or report['write_authorized'] is not False or report['season_closure_verified'] is not False:raise ValueError('Informe incompatible')
 b=c.execute('SELECT * FROM checkpoint WHERE sha=?',(baseline,)).fetchone();k=c.execute('SELECT * FROM checkpoint WHERE sha=?',(current,)).fetchone()
 if not b or not k or b['career']!=k['career'] or b['date']>=k['date'] or int(report['start'].replace('-',''))!=b['date'] or int(report['end'].replace('-',''))!=k['date'] or report['players']!=k['count']:raise ValueError('Estados no registrados o incompatibles')
 seen=set();parent=k['parent']
 while parent and parent!=baseline:
  if parent in seen:raise ValueError('Ciclo de ascendencia')
  seen.add(parent);p=c.execute('SELECT parent,career FROM checkpoint WHERE sha=?',(parent,)).fetchone()
  if not p or p['career']!=k['career']:raise ValueError('Ascendencia incompatible')
  parent=p['parent']
 if parent!=baseline:raise ValueError('Base no es ancestro registrado')
 if not c.execute('SELECT enabled FROM career WHERE id=?',(k['career'],)).fetchone()[0]:raise ValueError('Carrera desactivada')
 for x in proposal['rows']+proposal['inactivity']:
  if x.get('write_authorized') is not False:raise ValueError('Propuesta no es solo lectura')
 raw=canonical(dict(report=report,proposal=proposal));h=digest(raw)
 with c:
  c.execute('CREATE TABLE IF NOT EXISTS fresh_preview(baseline TEXT NOT NULL REFERENCES checkpoint(sha),checkpoint TEXT NOT NULL REFERENCES checkpoint(sha),motor TEXT NOT NULL,result_sha TEXT NOT NULL,result_json TEXT NOT NULL,PRIMARY KEY(baseline,checkpoint,motor))')
  r=c.execute('SELECT result_sha,result_json FROM fresh_preview WHERE baseline=? AND checkpoint=? AND motor=?',(baseline,current,'0.9.27')).fetchone()
  if r:
   if r['result_sha']!=digest(r['result_json']) or r['result_sha']!=h:raise ValueError('Previa distinta: no sobrescribir')
   return 'PREVIEW_CACHED'
  c.execute('INSERT INTO fresh_preview VALUES(?,?,?,?,?)',(baseline,current,'0.9.27',h,raw))
 return 'PREVIEW_ARCHIVED'
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('db_copy',type=Path);p.add_argument('baseline',type=Path);p.add_argument('current',type=Path);p.add_argument('preview_folder',type=Path);a=p.parse_args();verify_motor()
 if not a.db_copy.is_file():p.error('Se requiere una copia existente de la base de carreras')
 report=json.loads((a.preview_folder/'informe.json').read_text(encoding='utf-8'));proposal=json.loads((a.preview_folder/'propuesta.json').read_text(encoding='utf-8'))
 with sqlite3.connect(a.db_copy) as c: print(archive(c,sha(a.baseline),sha(a.current),report,proposal))
if __name__=='__main__':main()
