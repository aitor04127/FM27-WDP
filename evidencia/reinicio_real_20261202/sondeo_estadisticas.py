"""Read-only evidence for the three chosen clubs, not a production stats reader.
Usage from repository root (PYTHONPATH includes menu_0982, fmsave and real zstandard):
python -B evidencia/reinicio_real_20261202/sondeo_estadisticas.py SAVE.fm NEW.json
"""
import json, warnings, collections, time, sys
from pathlib import Path
import fmsave
from registro import sha_file
p=Path(sys.argv[1]);o=Path(sys.argv[2]);
if o.exists() or o.suffix.lower() != ".json": raise ValueError("New JSON report required")
before=sha_file(p)[0]
clubs={'Girona','Girona FC','RB Salzburg','FC Red Bull Salzburg','Red Bull Salzburg','Salzburg','Flamengo','CR Flamengo','Flamengo (RJ)'}
fields=('player_uid','player_name','kind','team_id','club_uid','club_name','club_short_name','team_slot','starts','substitute_appearances','minutes','rated_appearances','average_rating','goals','assists')
def row(x,extra=()): return {k:getattr(x,k) for k in (*fields,*extra)}
report={'file':p.name,'sha':before,'write_authorized':False,'game_writes':0,'annual_stats_verified':False}
with warnings.catch_warnings(record=True) as caught:
 warnings.simplefilter('always')
 with fmsave.open(p,strict=True) as s:
  report.update(build=s.info.build,game_date=str(s.info.game_date))
  print('reading current stats',flush=True)
  try:
   t=s.player_season_stats(); c=collections.Counter(); examples=[]
   for x in t:
    c[str(x.kind)]+=1
    if x.kind=='league' and ((x.club_name or '') in clubs or (x.club_short_name or '') in clubs) and x.starts+x.substitute_appearances>=15:examples.append(row(x))
   print('current done',c,len(examples),flush=True);report['current']={'counts':dict(c),'examples':examples}
  except Exception as e: report['current_error']=f'{type(e).__name__}: {e}';print(report['current_error'],flush=True)
  print('reading archive',flush=True)
  try:
   t=s.player_season_history(); c=collections.Counter(); refs=collections.Counter(); examples=[]
   for x in t:
    c[(str(x.kind),x.season_year)]+=1
    if x.kind=='league':
     refs[(x.season_year,x.competition_reference)]+=1
     if ((x.club_name or '') in clubs or (x.club_short_name or '') in clubs) and x.starts+x.substitute_appearances>=15:examples.append(row(x,('season_year','competition_reference')))
   report['history']={'counts':[{'kind':k,'year':y,'rows':n} for (k,y),n in sorted(c.items())],'league_references':[{'year':y,'reference':r,'rows':n} for (y,r),n in refs.most_common(100)],'examples':examples};print('archive done',len(t),len(examples),flush=True)
  except Exception as e: report['history_error']=f'{type(e).__name__}: {e}';print(report['history_error'],flush=True)
 report['warnings']=dict(collections.Counter(w.category.__name__ for w in caught))
if sha_file(p)[0]!=before: raise ValueError("Save modified during read")
with o.open('x') as f:json.dump(report,f,indent=2,ensure_ascii=False,allow_nan=False)
