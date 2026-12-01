"""v0.7 read-only fmsave adapter. No live writes, no automatic season closure."""
import argparse, csv, hashlib, json, math, sys, tempfile, warnings, traceback
from collections import Counter, defaultdict
from datetime import date, datetime
from importlib.metadata import version
from pathlib import Path

FIELDS='player_uid kind team_id club_uid club_name team_slot starts substitute_appearances minutes rated_appearances average_rating goals assists'.split()
OPTIONAL={
 'history':('player_season_history',FIELDS+['season_year','competition_reference']),
 'competitions':('competitions','id database_id name stage_ids'.split()),
 'fixtures':('fixtures','stage_id competition_id date season_start_year home_team_id away_team_id played'.split()),
 'injuries':('injuries','player_uid kind date team_id club_uid severity type_name'.split()),
 'rules':('competition_rules','kind competition_id fixtures_per_club promotion_places playoff_places relegation_places'.split()),
}

def jsonval(v):
    if v is None or isinstance(v,(str,bool,int)): return v
    if isinstance(v,float): return v if math.isfinite(v) else None
    if isinstance(v,(date,datetime)): return v.isoformat()
    if isinstance(v,(list,tuple)): return [jsonval(x) for x in v]
    return getattr(v,'name',str(v))

def row(obj,fields): return {k:jsonval(getattr(obj,k,None)) for k in fields}
def player(p):
    d=row(p,'uid unique_id name birth_date age club_uid club_name team_id team_slot natural_positions on_loan loan_parent_club_uid'.split())
    d['reader_uid']=d.pop('uid'); d['ca']=p.ability.current; d['pa']=p.ability.potential
    return d

def stats(s):
    d=row(s,FIELDS); d['kind']=getattr(s.kind,'name',str(s.kind)).upper(); return d

def nonneg(x): return type(x) is int and x>=0

def valid_stats(s):
    a,b,m,n=(s.get(k) for k in ('starts','substitute_appearances','minutes','rated_appearances'))
    r=s.get('average_rating')
    return all(nonneg(x) for x in (a,b,m,n)) and n<=a+b and (n==0 or type(r) in (float,int) and math.isfinite(r) and 1<=r<=10 and m>0)

def aggregate(players, rows):
    """Diagnostic only: use OVERALL rows alone. No guessed scope or season closure."""
    groups=defaultdict(list); counts=Counter(); kinds=Counter()
    for r in rows:
        kinds[r['kind']]+=1
        if r['player_uid'] not in players: counts['orphan_rows']+=1; continue
        if r['kind']=='OVERALL': groups[r['player_uid']].append(r)
    results=[]
    for uid,p in players.items():
        data=groups.get(uid,[]); status='single_overall_unverified_scope'; r=None
        if not data: status='no_overall'
        elif len(data)!=1: status='multiple_overall_requires_scope_validation'
        elif not valid_stats(data[0]): status='invalid_stats'
        else: r=data[0]
        if r and r['rated_appearances']==0: status='no_rated_matches'
        if r and (r['rated_appearances']<15 or r['minutes']<900): status='insufficient_sample'
        if not (type(p['ca']) is int and type(p['pa']) is int and 1<=p['ca']<=p['pa']<=200): status='invalid_ability'
        counts[status]+=1
        results.append({'reader_uid':uid,'unique_id':p['unique_id'],'name':p['name'],'club':p['club_name'],'ca':p['ca'],'pa':p['pa'],'age':p['age'],'status':status,'rated_matches':r['rated_appearances'] if r else None,'minutes':r['minutes'] if r else None,'rating':r['average_rating'] if r else None,'apps':r['starts']+r['substitute_appearances'] if r else None,'goals':r['goals'] if r else None,'assists':r['assists'] if r else None,'closed':False,'level':None,'expected':None})
    return results,dict(counts),dict(kinds)

def unique_players(rows):
    result={}
    for p in rows:
        u=p['reader_uid']
        if not nonneg(u) or u in result: raise ValueError(f'UID lector no valido o duplicado: {u}')
        result[u]=p
    if not result: raise ValueError('Sin jugadores')
    return result

def birth(v):
    if isinstance(v,dict):
        try: return date(v['year'],v['month'],v['day']).isoformat()
        except (ValueError,TypeError,KeyError): return None
    try: return date.fromisoformat(v).isoformat()
    except (ValueError,TypeError): return None

def crossmatch(players, snapshot, game_date):
    """Compare identity hypotheses, never authorize writes. Date + ID + birth + CA/PA + age."""
    if snapshot['game_date']!=game_date: raise ValueError('Fecha de partida distinta')
    live=defaultdict(list); ids=Counter(p['unique_id'] for p in players.values())
    for q in snapshot['players']: live[q['uid']].append(q)
    out=[]; counts=Counter()
    for p in players.values():
        u=p['unique_id']; candidates=live.get(u,[]) if nonneg(u) else []
        status='missing_or_ambiguous_unique_id'
        if nonneg(u) and ids[u]==1 and len(candidates)==1:
            q=candidates[0]
            b=birth(p['birth_date']); qb=birth(q.get('dateOfBirth'))
            same=b is not None and b==qb and p['age'] is not None and p['age']==q.get('age') and (p['ca'],p['pa'])==(q.get('currentAbility'),q.get('potentialAbility'))
            status='candidate_match' if same else 'identity_or_ability_mismatch'
        counts[status]+=1
        out.append(dict(reader_uid=p['reader_uid'],unique_id=u,live_uid=u if status=='candidate_match' else None,status=status))
    return out,dict(counts)

def dump(path,obj):
    with path.open('x',encoding='utf-8') as f: json.dump(obj,f,ensure_ascii=False,allow_nan=False,indent=2)
def lines(path,rows):
    n=0
    with path.open('x',encoding='utf-8') as f:
        for r in rows: f.write(json.dumps(r,ensure_ascii=False,allow_nan=False)+'\n'); n+=1
    return n

def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
    return h.hexdigest()

def extract(path,out,snapshot=None, reader=None):
    before=digest(path); out.mkdir(parents=True,exist_ok=False)
    report={'schema':1,'mode':'read_only_diagnostic','status':'error','sha256':before,'write_authorized':False,'season_closure_verified':False,'optional':{},'fmsave_version':None}
    try:
        if reader is None: import fmsave as reader
        report['fmsave_version']=version('fmsave') if reader.__name__=='fmsave' else 'test_double'
        print('Abriendo partida en solo lectura...',flush=True)
        with warnings.catch_warnings(record=True) as captured:
            warnings.simplefilter('always')
            with reader.open(path,strict=True) as save:
                info=save.info; report.update(game=info.game,build=info.build,known_build=info.known_build,game_date=jsonval(info.game_date))
                if info.game!='FM27' or info.game_date is None: raise ValueError('Se requiere FM27 con fecha legible')
                print(f'Leyendo jugadores: {info.game} {info.build}, {info.game_date}',flush=True)
                players=unique_players(player(p) for p in save.players())
                lines(out/'players.jsonl',players.values()); report['players']=len(players)
                print(f'Jugadores: {len(players)}. Leyendo estadisticas...',flush=True)
                raw=[stats(r) for r in save.player_season_stats()]; report['stats_rows']=lines(out/'current_stats.jsonl',raw)
                summaries,counts,kinds=aggregate(players,raw); del raw
                lines(out/'summary.jsonl',summaries); report.update(counts=counts,kinds=kinds)
                report['dani_reference']=[r for r in summaries if r['name']=='Dani Fernández' and 'girona' in (r['club'] or '').lower()]
                for name,(method,fields) in OPTIONAL.items():
                    try:
                        print(f'Leyendo bloque opcional: {name}',flush=True)
                        count=lines(out/(name+'.jsonl'),(row(r,fields) for r in getattr(save,method)()))
                        report['optional'][name]={'status':'decoded_unverified','rows':count}
                    except Exception as e:
                        (out/(name+'.jsonl')).unlink(missing_ok=True)
                        report['optional'][name]={'status':'unavailable','error':f'{type(e).__name__}: {e}'}
                if snapshot:
                    mapping,c=crossmatch(players,snapshot,int(info.game_date.strftime('%Y%m%d')))
                    lines(out/'uid_candidates.jsonl',mapping); report['uid_candidates']=c
            report['warnings']=dict(Counter(w.category.__name__ for w in captured))
        if digest(path)!=before: raise ValueError('El archivo cambio durante la lectura; descartar salida')
        report['status']='decoded_not_validated'
    except Exception as exc:
        report['error']=f'{type(exc).__name__}: {exc}'
        traceback.print_exc()
    finally: dump(out/'diagnostico.json',report)
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('save',type=Path); p.add_argument('out',type=Path); p.add_argument('--snapshot',type=Path); a=p.parse_args()
    if not a.save.is_file() or a.save.suffix.lower()!='.fm': p.error('Necesitas una copia de una partida .fm')
    try: report=extract(a.save,a.out,json.loads(a.snapshot.read_text(encoding='utf-8-sig')) if a.snapshot else None)
    except Exception as exc: sys.exit(f'{type(exc).__name__}: {exc}')
    print(json.dumps(report,ensure_ascii=False,indent=2)); return 0 if report['status']=='decoded_not_validated' else 1
if __name__=='__main__': sys.exit(main())
