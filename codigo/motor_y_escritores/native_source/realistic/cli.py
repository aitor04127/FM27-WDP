"""Offline prototype CLI. Requires explicit save identity and verified inputs; no game writes."""
import argparse, json, csv, math, sys
from pathlib import Path
from datetime import datetime
from collections import defaultdict, Counter
from engine import Player, Season, evaluate
from ledger import Ledger

def load(path):
    with open(path,encoding='utf-8-sig') as f: return json.load(f)
def dump(path,obj):
    with open(path,'x',encoding='utf-8') as f: json.dump(obj,f,ensure_ascii=False,allow_nan=False,indent=2)
def unique(rows):
    result={}
    for r in rows:
        uid=r['uid']
        if type(uid) is not int or uid<=0 or uid in result: raise ValueError(f'UID invalido o duplicado: {uid}')
        result[uid]=r
    return result

def plan(snapshot, stats, save, ledger):
    if not ledger.enabled(save): raise ValueError('Partida desactivada: no se calcula ni archiva')
    if snapshot['schema']!=1 or stats['schema']!=1 or stats['save_id']!=save or snapshot['game_date']!=stats['game_date'] or snapshot['build']!=stats['build']:
        raise ValueError('Esquema, fecha, compilacion o identificador incompatible')
    date=datetime.strptime(str(snapshot['game_date']), '%Y%m%d').date()
    players=unique(snapshot['players']); data=unique(stats['players']); rows=[]
    for uid,s in data.items():
        p=players.get(uid)
        year=s['year']; end=datetime.strptime(str(s['season_end']), '%Y%m%d').date()
        base={'uid':uid,'year':year,'season_end':s['season_end'],'name':p['name'] if p else None}
        if not p or (p['currentAbility'],p['potentialAbility'])!=(s['ca'],s['pa']): rows.append(dict(base,status='unmatched_or_changed')); continue
        if s.get('closed') is not True or end>date or end.year!=year: rows.append(dict(base,status='season_not_verified')); continue
        if year<ledger.first_year(save): rows.append(dict(base,status='before_activation')); continue
        if ledger.exists(save,uid,year): rows.append(dict(base,status='already_archived')); continue
        if any(s.get(k) is None for k in ('rating','rated_matches','minutes','level','expected')) or p.get('age') is None: rows.append(dict(base,status='missing_data')); continue
        pos=p.get('positions') or []
        player=Player(p['currentAbility'],p['potentialAbility'],p['age'],bool(pos and pos[0].lower()=='gk'))
        season=Season(year,s['rating'],s['rated_matches'],s['minutes'],s['level'],s['expected'],s.get('award_pa',0),s.get('award_ca',0),s.get('injury'),s.get('promoted'))
        result=evaluate(player,season,ledger.history(save,uid,year))
        rows.append(dict(base,club=p.get('club'),rating=season.rating,minutes=season.minutes,rated_matches=season.rated_matches,**result.to_dict()))
    return {'mode':'preview_only','save_id':save,'game_date':snapshot['game_date'],'build':snapshot['build'],'players':rows,'counts':dict(Counter(r['status'] for r in rows))}

def demo(src,dst,level):
    # CSV has no UID/minutes or competition metadata. Separate simulation only; no ledger writes.
    with open(src,encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f))
    clubs=defaultdict(list); cohorts=defaultdict(list); poscoh=defaultdict(list)
    for r in rows: clubs[r['club_name']].append(int(r['ability_current']))
    from statistics import median,mean
    med={k:median(v) for k,v in clubs.items()}
    def cohort(r):
        position=(r['natural_positions'].split() or ['unknown'])[0]
        d=int(r['ability_current'])-med[r['club_name']]; b=sum(d>=t for t in [-20,-5,10,25]); return position,b
    for r in rows:
        if r['average_rating'] and r['apps'] and int(float(r['apps']))>=15:
            k=cohort(r); v=float(r['average_rating']); cohorts[k].append(v); poscoh[k[0]].append(v)
    expected_by_cohort={k:(sum(vals)+50*mean(poscoh[k[0]]))/(len(vals)+50) for k,vals in cohorts.items()}
    position_means={k:mean(vals) for k,vals in poscoh.items()}
    changes=[]; counts=Counter(); sums=[0,0]; dani=[]
    with open(dst,'x',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f); w.writerow(['fila_csv_sin_uid','nombre','club','edad','ca','pa','nota','partidos','ca_propuesta','pa_propuesta','delta_ca','delta_pa','estado'])
        for i,r in enumerate(rows,2):
            ca,pa,age=map(int,(r['ability_current'],r['ability_potential'],r['age'])); status='missing_data'; nc,np=ca,pa
            if r['average_rating'] and r['apps']:
                k=cohort(r); expected=expected_by_cohort.get(k,position_means.get(k[0],6.85))
                d=evaluate(Player(ca,pa,age,k[0]=='GK'),Season(2027,float(r['average_rating']),int(float(r['apps'])),None,level,expected),allow_missing_minutes=True)
                nc,np,status=d.new_ca,d.new_pa,d.status
            counts[status]+=1; sums[0]+=nc-ca; sums[1]+=np-pa
            if status=='preview_not_applied': changes.append(np-pa)
            if r['name']=='Dani Fernández' and r['club_name']=='Girona F.C.': dani.append([ca,pa,nc,np])
            w.writerow([i,r['name'],r['club_name'],age,ca,pa,r['average_rating'],r['apps'],nc,np,nc-ca,np-pa,status])
    print(json.dumps({'mode':'CSV simulation only, no UIDs or minutes','total':len(rows),'counts':dict(counts),'pa_up':sum(v>0 for v in changes),'pa_same':sum(v==0 for v in changes),'pa_down':sum(v<0 for v in changes),'net_ca':sums[0],'net_pa':sums[1],'dani':dani},ensure_ascii=False,indent=2))

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--db',default='realistic_history.sqlite3'); sub=p.add_subparsers(dest='cmd',required=True)
    s=sub.add_parser('configure'); s.add_argument('save'); s.add_argument('state',choices=['on','off']); s.add_argument('--first-year',type=int)
    s=sub.add_parser('plan'); s.add_argument('save'); s.add_argument('snapshot'); s.add_argument('stats'); s.add_argument('output'); s.add_argument('--archive-preview',action='store_true')
    s=sub.add_parser('history'); s.add_argument('save'); s.add_argument('uid',type=int)
    s=sub.add_parser('demo'); s.add_argument('csv'); s.add_argument('output'); s.add_argument('--level',type=float,default=.8)
    a=p.parse_args()
    if a.cmd=='demo': demo(a.csv,a.output,a.level); return
    l=Ledger(a.db)
    try:
        if a.cmd=='configure': l.configure(a.save,a.state=='on',a.first_year)
        if a.cmd=='history': print(json.dumps(l.rows(a.save,a.uid),ensure_ascii=False,indent=2))
        if a.cmd=='plan':
            result=plan(load(a.snapshot),load(a.stats),a.save,l); dump(a.output,result)
            if a.archive_preview: l.archive(a.save,result['players'])
            print(result['counts'])
    finally: l.close()
if __name__=='__main__':
    try: main()
    except (ValueError,KeyError,TypeError,OSError) as exc: sys.exit(str(exc))
