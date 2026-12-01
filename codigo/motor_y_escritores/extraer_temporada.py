"""0.9.41: fresh season preview from two explicitly selected saves. No game writes."""
import argparse,collections,datetime as dt,hashlib,json,math,warnings
from pathlib import Path
from motor_equilibrio import run,stats
BUILD='27.1.1+2511875'
ROOT=Path(__file__).resolve().parent
METRICS=('expected_goals_per_90','expected_assists_per_90','key_passes_per_90','tackles_completed_per_90','interceptions_per_90','headers_won_percent','pass_completion_percent','dribbles_per_90','save_percent','clean_sheets','mistakes_leading_to_goal')
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def date(s):return dt.date.fromisoformat(s)
def age(b,d):return d.year-b.year-((d.month,d.day)<(b.month,b.day))
def num(x):return type(x) in (int,float) and math.isfinite(x)
def verify_motor():
 for l in (ROOT/'MOTOR_SHA256.txt').read_text().splitlines():
  h,n=l.split()
  if sha(ROOT/n)!=h:raise ValueError('Motor alterado')
def read_save(path,full):
 import fmsave
 before=sha(path)
 with warnings.catch_warnings(record=True) as w:
  warnings.simplefilter('always')
  with fmsave.open(path,strict=True) as s:
   info=s.info
   if info.game!='FM27' or info.build!=BUILD or not info.game_date:raise ValueError('Build/fecha incompatible')
   print('Jugadores:',path.name,flush=True)
   with s._context.section('game_db'):
    players=[dict(reader=p.uid,uid=p.unique_id,birth=p.birth_date.isoformat() if p.birth_date else None,name=p.name,ca=p.ability.current,pa=p.ability.potential,team=p.team_id,position=p.natural_positions[0].upper() if p.natural_positions else None) for p in s.players()]
    result=dict(sha=before,game_date=info.game_date.isoformat(),build=info.build,players=players)
    if full:
     print('Estadisticas',flush=True);league=[];activity=collections.defaultdict(list);total=0
     for r in s.player_season_stats():
      total+=1
      if r.kind.name in ('LEAGUE','CUP','CONTINENTAL','INTERNATIONAL','OVERALL'):activity[r.player_uid].append([r.starts+r.substitute_appearances,r.minutes])
      if r.kind.name=='LEAGUE':league.append(dict(reader=r.player_uid,team=r.team_id,slot=r.team_slot,apps=r.starts+r.substitute_appearances,rated=r.rated_appearances,minutes=r.minutes,rating=r.average_rating,goals=r.goals,assists=r.assists,advanced={k:getattr(r,k) if num(getattr(r,k)) else None for k in METRICS}))
     result.update(league=league,activity=dict(activity),stats_count=total)
     print('Calendario',flush=True)
     result['fixtures']=[dict(comp=f.competition_id,season=f.season_start_year,date=f.date.isoformat() if f.date else None,home=f.home_team_id,away=f.away_team_id,played=f.played) for f in s.fixtures()]
     print('Lesiones',flush=True)
     result['injuries']=[dict(reader=i.player_uid,date=i.date.isoformat() if i.date else None,severity=i.severity.label.name if i.severity else None,kind=i.kind.name,type_id=i.type_id) for i in s.injuries()]
  result['warnings']=dict(collections.Counter(x.category.__name__ for x in w))
 if sha(path)!=before:raise ValueError('Guardado cambiado durante lectura')
 return result

def unique(rows):
 counts=collections.Counter(p['uid'] for p in rows if type(p['uid']) is int and p['uid']>0)
 return {p['uid']:p for p in rows if counts[p['uid']]==1 and p['birth'] and type(p['ca']) is int and type(p['pa']) is int and 1<=p['ca']<=p['pa']<=200}
def prepare(old,cur):
 if old['build']!=BUILD or cur['build']!=BUILD:raise ValueError('Build incompatible')
 start,end=date(old['game_date']),date(cur['game_date'])
 if not 240<=(end-start).days<=450 or old['sha']==cur['sha']:raise ValueError('Se requieren estados separados entre 240 y 450 dias')
 prev=unique(old['players']);current=unique(cur['players']);common={u for u,p in current.items() if u in prev and p['birth']==prev[u]['birth']}
 if not prev or not current or len(common)<.75*min(len(prev),len(current)):raise ValueError('Continuidad insuficiente')
 if len({p['reader'] for p in current.values()})!=len(current):raise ValueError('Indice lector duplicado')
 groups=collections.defaultdict(list)
 for f in cur['fixtures']:
  if f['comp'] is not None and f['season'] is not None:groups[f['comp'],f['season']].append(f)
 by_team=collections.defaultdict(list);cal=[]
 for (comp,season),fs in groups.items():
  dates=[date(f['date']) for f in fs if f['date']]
  if len(dates)!=len(fs) or not dates:continue
  first,last=min(dates),max(dates)
  if first<start-dt.timedelta(days=45) or first>start+dt.timedelta(days=90) or last>end or last<end-dt.timedelta(days=90) or (last-first).days<180 or any(f['played'] is not True for f in fs):continue
  tc=collections.Counter(t for f in fs for t in (f['home'],f['away']))
  if len(tc)<6:continue
  for t,n in tc.items():
   if n>=15:by_team[t].append((n,comp,season))
  cal.append(dict(competition=comp,season_start=season,first=first.isoformat(),last=last.isoformat(),observed=len(fs),closure_verified=False))
 rows=[];inactive=[];held=collections.Counter();by_player=collections.defaultdict(list)
 for r in cur['league']:by_player[r['reader']].append(r)
 injury={i['reader'] for i in cur['injuries'] if i['reader'] is not None and (i['date'] is None or start<=date(i['date'])<=end) and i['severity'] in ('MAJOR','UNKNOWN',None)}
 for u,p in current.items():
  if u not in common:held['no_baseline_identity']+=1;continue
  if not p['position']:held['no_position']+=1;continue
  b=date(p['birth']);prior=prev[u];a=cur['activity'].get(p['reader'],cur['activity'].get(str(p['reader']),[]));rs=[r for r in by_player[p['reader']] if r['apps'] or r['minutes']]
  base=dict(uid=u,name=p['name'],birth=p['birth'],ca=p['ca'],pa=p['pa'],start_ca=prior['ca'],age=age(b,end),position=p['position'],season=end.year,write_authorized=False)
  if not rs:
   if a and all(x==[0,0] for x in a):inactive.append(dict(base,coverage_verified=False,injury_status_known=False,years=[]))
   held['no_active_league_row']+=1;continue
  if len(rs)!=1:held['multiple_league_rows']+=1;continue
  r=rs[0]
  if r['slot']!=0 or r['team']!=p['team']:held['not_current_first_team_slot']+=1;continue
  if not (type(r['rated']) is int and type(r['apps']) is int and type(r['minutes']) is int and 15<=r['rated']<=r['apps'] and r['minutes']>=900 and num(r['rating']) and 1<=r['rating']<=10 and all(type(r[k]) is int and r[k]>=0 for k in ('goals','assists'))):held['insufficient_or_invalid_stats']+=1;continue
  options=sorted((x for x in by_team[r['team']] if x[0]>=r['apps']),reverse=True)
  if not options or (len(options)>1 and options[0][0]-options[1][0]<10):held['ambiguous_or_incomplete_calendar']+=1;continue
  n,comp,season=options[0]
  rows.append(dict(base,age_start=age(b,start),competition=comp,season_start=season,fixture_count=n,league_rating=r['rating'],league_matches=r['rated'],league_minutes=r['minutes'],goals90=r['goals']*90/r['minutes'],assists90=r['assists']*90/r['minutes'],advanced=r['advanced'],major_injury=p['reader'] in injury,prior_comparable=[],competition_confirmed=False,season_closed=False,identity_verified=False))
 seasons_by_comp=collections.defaultdict(set)
 for r in rows:seasons_by_comp[r['competition']].add(r['season_start'])
 ambiguous={k for k,v in seasons_by_comp.items() if len(v)>1}
 if ambiguous:
  held['mixed_season_competition']+=sum(r['competition'] in ambiguous for r in rows)
  rows=[r for r in rows if r['competition'] not in ambiguous]
 return dict(rows=rows,inactivity_candidates=inactive),cal,dict(baseline=old['sha'],checkpoint=cur['sha'],start=start.isoformat(),end=end.isoformat(),players=len(cur['players']),decoded_unique=len(current),baseline_matches=len(common),stats_rows=cur['stats_count'],fixtures=len(cur['fixtures']),injuries=len(cur['injuries']),calendar_candidates=len(cal),comparative_candidates=len(rows),inactivity_candidates=len(inactive),held=dict(held),warnings=cur['warnings'],native_save_identity_verified=False,season_closure_verified=False,write_authorized=False)
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('baseline',type=Path);p.add_argument('current',type=Path);p.add_argument('out',type=Path);p.add_argument('--confirm-same-career',action='store_true');a=p.parse_args()
 if not a.confirm_same_career:p.error('Seleccion explicita de dos guardados de la misma carrera requerida')
 verify_motor();a.out.mkdir(parents=True,exist_ok=False)
 old=read_save(a.baseline,False);cur=read_save(a.current,True)
 data,cal,meta=prepare(old,cur);result=run(data);ev=[x for x in result['rows'] if x['status']=='preview_only'];meta.update(evaluated=len(ev),metrics=stats(ev),inactivity_held=sum(x['status']=='held_inactivity_unverified' for x in result['inactivity']))
 for n,o in [('entrada.json',data),('calendario.json',cal),('propuesta.json',result),('informe.json',meta)]: (a.out/n).write_text(json.dumps(o,ensure_ascii=False,allow_nan=False,sort_keys=True),encoding='utf-8')
 print(json.dumps(meta,indent=2,ensure_ascii=False))
if __name__=='__main__':main()
