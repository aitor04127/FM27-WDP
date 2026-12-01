"""Offline audit of three explicitly identified Girona saves; never writes game files."""
import argparse, datetime as dt, json, statistics, collections
from pathlib import Path
from extraer_temporada import read_save, unique, sha, verify_motor, prepare, age
from motor_equilibrio import run, stats
SAVES = [
 ('GIRONA_TEST_MUNDIAL_v086.fm','90ba374e90967833f927f1aaaa6ef84b1f67c250e2270cf7563d087ca9d106f6','2027-06-21',62904),
 ('GIRONA_TEST_MUNDIAL_TEST_EVOLUCION_v086.fm','69383d2a9714b3d0b9131608848eda9ec1eee4e1e497e1644a671320a02edb5d','2027-07-21',61891),
 ('GIRONA_TEST_2028v086.fm','0680bef63fb5ddf37a26504c130d0f52e1aa8811623fce4a2897f95d1c3a9af6','2028-06-21',64327),
]
def summary(vals):
 return dict(up=sum(v>0 for v in vals),down=sum(v<0 for v in vals),same=sum(v==0 for v in vals),net=sum(vals),mean=round(statistics.mean(vals),5) if vals else None)
def comparison(old,new):
 a,b=unique(old['players']),unique(new['players']); common=sorted(u for u in a.keys()&b.keys() if a[u]['birth']==b[u]['birth'])
 def metrics(ids):
  return dict(matched=len(ids),**{field:summary([b[u][field]-a[u][field] for u in ids]) for field in ('ca','pa')})
 end=dt.date.fromisoformat(new['game_date']);groups=collections.defaultdict(list)
 for u in common:
  try: y=age(dt.date.fromisoformat(b[u]['birth']),end)
  except ValueError: continue
  label=next((f'{lo}-{hi}' for lo,hi in [(0,18),(19,23),(24,28),(29,33),(34,100)] if lo<=y<=hi),'unknown');groups[label].append(u)
 return dict(start=old['game_date'],end=new['game_date'],start_sha=old['sha'],end_sha=new['sha'],decoded_start=len(a),decoded_end=len(b),same_uid_birth_conflict=len(a.keys()&b.keys())-len(common),only_in_start_valid=len(a.keys()-b.keys()),only_in_end_valid=len(b.keys()-a.keys()),overall=metrics(common),by_age_at_end={k:metrics(v) for k,v in sorted(groups.items())},attribution='Observed changes only; FM and prior WDP effects cannot be separated from these snapshots.')
def preview(old,new):
 data,_,report=prepare(old,new);result=run(data);ev=[x for x in result['rows'] if x['status']=='preview_only']; fields=('uid','name','age','position','ca','pa','new_ca','new_pa','delta_ca','delta_pa','reasons')
 examples=lambda seq:[{k:x[k] for k in fields if k in x} for x in seq[:12]]
 report.update(evaluated=len(ev),metrics=stats(ev),inactivity_held=sum(x['status']=='held_inactivity_unverified' for x in result['inactivity']),examples_up=examples(sorted((x for x in ev if x['delta_pa']>0),key=lambda x:-x['delta_pa'])),examples_down=examples(sorted((x for x in ev if x['delta_pa']<0),key=lambda x:x['delta_pa'])),write_authorized=False)
 return report
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder',type=Path);a=p.parse_args();verify_motor();paths=[a.folder/n for n,_,_,_ in SAVES]
 for path,(_,h,_,_) in zip(paths,SAVES):
  if not path.is_file() or sha(path)!=h:raise ValueError(f'Falta archivo original o SHA-256 distinto: {path.name}')
 states=[]
 for i,(path,(_,h,date,count)) in enumerate(zip(paths,SAVES)):
  s=read_save(path,i==2)
  if (s['sha'],s['game_date'],len(s['players']))!=(h,date,count):raise ValueError('Referencia incompatible: '+path.name)
  states.append(s)
 print('Comparando las tres referencias y recalculando propuestas de solo lectura...',flush=True)
 reports=[]
 for old in states[:2]:
  try: reports.append(preview(old,states[2]))
  except ValueError as e: reports.append(dict(baseline=old['sha'],status='REJECTED',reason=str(e),write_authorized=False))
 cur=states[2];result=dict(schema=1,tool='WDP offline comparison 0.9.52',write_authorized=False,native_save_identity_verified=False,season_closure_verified=False,references=[dict(name=n,sha=s['sha'],date=s['game_date'],players=len(s['players']),warnings=s['warnings']) for (n,_,_,_),s in zip(SAVES,states)],comparisons=[comparison(states[i],states[j]) for i,j in [(0,1),(1,2),(0,2)]],fresh_previews=reports,injury_record_counts=dict(collections.Counter(str(x['severity']) for x in cur['injuries'])),limitations=['Old motor 0.9.27, not advanced prototype.','No verified injury duration or recovery; counts only.','No authorization or in-game changes.'])
 for path,(_,h,_,_) in zip(paths,SAVES):
  if sha(path)!=h:raise ValueError('Un guardado cambio durante el analisis')
 out=Path(__file__).resolve().parent/('comparacion_girona_'+dt.datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json')
 with out.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)
 print('Informe creado:',out,flush=True)
if __name__=='__main__':main()
