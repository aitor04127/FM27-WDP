"""World preview from actual decoded FM statistics. Never writes to FM or archives a season.
Scope reconciliation is arithmetic evidence, not proof of season closure or game compatibility.
"""
import argparse, csv, json, math, sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median, mean
from datetime import date
from engine import Player, Season, evaluate
from extract_v07 import valid_stats, unique_players, crossmatch, dump, lines, digest, birth

OFFICIAL={'LEAGUE','CUP','CONTINENTAL'}
TOTALS=('starts','substitute_appearances','minutes','rated_appearances','goals','assists')
def read_rows(path):
    with path.open(encoding='utf-8-sig') as f:
        for line in f: yield json.loads(line)
def read_json(path): return json.loads(path.read_text(encoding='utf-8-sig'))

def scope(p,rows):
    overall=[r for r in rows if r['kind']=='OVERALL']
    if len(overall)!=1: return ('no_overall' if not overall else 'multiple_overall'),None
    o=overall[0]
    if not valid_stats(o): return 'invalid_overall',None
    if o['rated_appearances']<15 or o['minutes']<900: return 'insufficient_sample',None
    parts=[r for r in rows if r['kind'] in OFFICIAL]
    if not parts or any(not valid_stats(r) for r in parts): return 'invalid_components',None
    if o.get('team_id') is None or o.get('team_id')!=p.get('team_id') or o.get('club_uid')!=p.get('club_uid') or any(r.get('team_id')!=o['team_id'] or r.get('club_uid')!=o['club_uid'] or r.get('team_slot')!=o.get('team_slot') for r in parts): return 'team_scope_ambiguous',None
    if len({r['kind'] for r in parts})!=len(parts): return 'duplicate_component',None
    if any(type(r.get(k)) is not int or r[k]<0 for r in [o,*parts] for k in TOTALS): return 'invalid_totals',None
    if any(sum(r[k] for r in parts)!=o[k] for k in TOTALS): return 'component_totals_mismatch',None
    weighted=sum(r['average_rating']*r['rated_appearances'] for r in parts if r['rated_appearances'])/o['rated_appearances']
    if abs(weighted-o['average_rating'])>0.005: return 'rating_mismatch',None
    return 'scope_reconciled',o

def role(p):
    # Conservative single-position cohort; multi-position assignment is deterministic, not actual match position.
    return (p.get('natural_positions') or ['UNKNOWN'])[0]

def build_preview(players, raw, year, level):
    if not .5<=level<=1: raise ValueError('Nivel hipotetico fuera de rango')
    groups=defaultdict(list); teams=defaultdict(list); ids=Counter(p.get('unique_id') for p in players.values())
    for r in raw:
        if r['player_uid'] in players: groups[r['player_uid']].append(r)
    for p in players.values():
        if p.get('team_id') is not None and type(p.get('ca')) is int and 1<=p['ca']<=200: teams[p['team_id']].append(p['ca'])
    med={k:median(v) for k,v in teams.items()}
    def cohort(p): return role(p),sum(p['ca']-med[p['team_id']]>=t for t in (-20,-5,10,25))
    selected={}; status={}; cohorts=defaultdict(list); role_ratings=defaultdict(list)
    for uid,p in players.items():
        if type(p.get('unique_id')) is not int or p['unique_id']<=0 or ids[p['unique_id']]!=1 or not birth(p.get('birth_date')): status[uid]='unverified_identity'; continue
        if not (type(p.get('ca')) is type(p.get('pa')) is type(p.get('age')) is int and 1<=p['ca']<=p['pa']<=200 and 14<=p['age']<=65): status[uid]='invalid_ability_age'; continue
        st,o=scope(p,groups[uid]); status[uid]=st
        if not o: continue
        if p['team_id'] not in med or role(p)=='UNKNOWN': status[uid]='missing_cohort'; continue
        k=cohort(p); rating=o['average_rating']; cohorts[k].append(rating); role_ratings[k[0]].append(rating); selected[uid]=o
    sums={k:sum(v) for k,v in cohorts.items()}; role_sums={k:sum(v) for k,v in role_ratings.items()}
    result=[]
    for uid,p in players.items():
        row=dict(reader_uid=uid,uid=p.get('unique_id'),name=p.get('name'),club=p.get('club_name'),birth_date=p.get('birth_date'),age=p.get('age'),position=role(p),team_id=p.get('team_id'),year=year,ca=p.get('ca'),pa=p.get('pa'),status=status[uid],write_authorized=False,season_closed=False)
        if uid in selected:
            o=selected[uid]; k=cohort(p); vals=cohorts[k]; r=o['average_rating']; prior=role_ratings[k[0]]
            # Leave the player's own rating out of his benchmark. Shrink to role mean with 50 observations.
            if len(prior)<2: expected=6.85
            else: expected=(sums[k]-r+50*((role_sums[k[0]]-r)/(len(prior)-1)))/(len(vals)-1+50)
            # No history, injury, promotion or award is asserted from unverified blocks.
            d=evaluate(Player(p['ca'],p['pa'],p['age'],role(p)=='GK'),Season(year,r,o['rated_appearances'],o['minutes'],level,expected))
            row.update(rating=r,rated_matches=o['rated_appearances'],minutes=o['minutes'],goals=o['goals'],assists=o['assists'],expected=expected,level_hypothesis=level,**{k:v for k,v in d.to_dict().items() if k not in ('status','ca','pa')},status='hypothetical_preview' if d.status=='preview_not_applied' else d.status)
        result.append(row)
    return result

def report(rows):
    eligible=[r for r in rows if r['status']=='hypothetical_preview']; changes=Counter('up' if r['delta_pa']>0 else 'down' if r['delta_pa']<0 else 'same' for r in eligible)
    return dict(total=len(rows),counts=dict(Counter(r['status'] for r in rows)),evaluated=len(eligible),pa_distribution=dict(changes),net_pa=sum(r['delta_pa'] for r in eligible),net_ca=sum(r['delta_ca'] for r in eligible),dani=[r for r in rows if r['uid']==2000320997])

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('extraction',type=Path); p.add_argument('out',type=Path); p.add_argument('--snapshot',type=Path); p.add_argument('--save',type=Path,required=True); p.add_argument('--level',type=float,default=.8); a=p.parse_args()
    root=a.extraction; diag=read_json(root/'diagnostico.json'); before=digest(a.save)
    if diag['sha256']!=before or diag['status']!='decoded_not_validated' or diag['game']!='FM27': p.error('La extraccion no coincide con la partida original')
    players=unique_players(read_rows(root/'players.jsonl')); stats=list(read_rows(root/'current_stats.jsonl'))
    if len(players)!=diag['players'] or len(stats)!=diag['stats_rows']: p.error('Extraccion incompleta')
    a.out.mkdir(parents=True,exist_ok=False)
    year=date.fromisoformat(diag['game_date']).year
    rows=build_preview(players,stats,year,a.level); r=report(rows)
    r.update(mode='hypothetical_read_only',source_sha256=before,game_date=diag['game_date'],build=diag['build'],reader_known_build=diag['known_build'],level_hypothesis=a.level,write_authorized=False,season_closure_verified=False,blocking_reasons=['No cierre individual verificado','Nivel competitivo hipotetico','No memoria previa aplicada ni premios verificados','No identidad persistente de partida verificada','Escritura nativa no probada'])
    if a.snapshot:
        mapping,counts=crossmatch(players,read_json(a.snapshot),int(diag['game_date'].replace('-',''))); lines(a.out/'uid_candidates.jsonl',mapping); r['live_identity_candidates']=counts
    else: r['blocking_reasons'].append('Sin snapshot del juego en ejecucion')
    if not diag['known_build']: r['blocking_reasons'].append('Compilacion no validada oficialmente por fmsave')
    if digest(a.save)!=before: raise ValueError('La partida cambio: descartar resultados')
    lines(a.out/'preview.jsonl',rows)
    fields=['uid','name','club','age','position','ca','pa','rating','rated_matches','minutes','expected','level_hypothesis','new_ca','new_pa','delta_ca','delta_pa','status','write_authorized']
    with (a.out/'preview.csv').open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore'); w.writeheader(); w.writerows(rows)
    dump(a.out/'report.json',r); print(json.dumps(r,ensure_ascii=False,indent=2))
if __name__=='__main__': sys.exit(main())
