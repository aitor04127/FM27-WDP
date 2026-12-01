"""Read-only calendar evidence from a selected FM27 save."""
import argparse,json,collections,warnings
from pathlib import Path
from extraer_temporada import sha,BUILD

def extract(path):
 import fmsave
 h=sha(path)
 with warnings.catch_warnings(record=True) as w:
  warnings.simplefilter('always')
  with fmsave.open(path,strict=True) as s:
   if s.info.game!='FM27' or s.info.build!=BUILD or not s.info.game_date:raise ValueError('Build/fecha incompatible')
   print('Calendario',flush=True)
   fs=[dict(comp=f.competition_id,season=f.season_start_year,stage=f.stage_id,date=f.date.isoformat() if f.date else None,home=f.home_team_id,away=f.away_team_id,played=f.played,hg=f.home_goals,ag=f.away_goals) for f in s.fixtures()]
   print('Clasificaciones',flush=True)
   ts=[dict(comp=t.competition_id,count=t.club_count,rows=[dict(team=r.team_id,played=r.played,won=r.won,drawn=r.drawn,lost=r.lost,gf=r.goals_for,ga=r.goals_against,rounds=r.rounds_per_venue,matches=[dict(side=str(m.home_or_away) if m.home_or_away is not None else None,opponent=m.opponent_team_id,gf=m.goals_for,ga=m.goals_against) for m in r.matches]) for r in t.rows]) for t in s.league_tables()]
   print('Fases',flush=True)
   stages=[dict(id=t.id,comp=t.competition_id,round=t.round.raw if t.round is not None else None,group=t.group_id) for t in s.stages()]
   out=dict(schema=1,checkpoint=h,build=s.info.build,date=s.info.game_date.isoformat(),fixtures=fs,tables=ts,stages=stages,warnings=dict(collections.Counter(x.category.__name__ for x in w)))
 if sha(path)!=h:raise ValueError('Guardado modificado durante lectura')
 return out
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('save',type=Path);p.add_argument('out',type=Path);a=p.parse_args()
 out=extract(a.save)
 with a.out.open('x',encoding='utf-8') as f:json.dump(out,f,ensure_ascii=False,allow_nan=False)
