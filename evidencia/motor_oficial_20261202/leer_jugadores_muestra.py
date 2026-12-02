import sys,json
from pathlib import Path
from extraer_temporada import read_save
r=json.load(open('evidencia/oficiales_20261202/resultado.json')); ids={p['player_uid'] for c in r['clubs'] for p in c['rows']}
for path,out in zip(sys.argv[1:3],sys.argv[3:5]):
 d=read_save(Path(path),False);d['population']=len(d['players']);d['players']=[p for p in d['players'] if p['reader'] in ids];print('sample',len(d['players']),flush=True);Path(out).write_text(json.dumps(d,indent=2,ensure_ascii=False))
