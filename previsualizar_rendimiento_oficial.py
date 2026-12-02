"""Join official club candidates to actual player abilities, never to the writer."""
import argparse
from collections import Counter, defaultdict
import datetime as dt
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'codigo/motor_y_escritores'))
from motor_oficial import MODE, preview
from extraer_temporada import age, read_save, verify_motor
from diagnosticar_oficiales import report

def index(rows):
    out=defaultdict(list)
    for r in rows:out[r['reader']].append(r)
    return out

def bind(result,old,cur,old_stats,cur_stats):
    if result.get('status')!='OFFICIAL_CLUB_WINDOW_CANDIDATES_ONLY' or result.get('write_authorized') is not False:raise ValueError('UNEXPECTED_REPORT')
    if (old['sha'],cur['sha'])!=(result['baseline'],result['checkpoint']) or [old['game_date'],cur['game_date']]!=result['window'] or old['build']!=cur['build'] or any((a['sha'],a['game_date'],a['build'])!=(b['sha'],b['game_date'],b['build']) for a,b in ((old,old_stats),(cur,cur_stats))):raise ValueError('CHECKPOINT_MISMATCH')
    start,end=map(dt.date.fromisoformat,result['window']);a=index(old['players']);b=index(cur['players']);held=Counter();rows=[]
    maps=[]
    for snapshot in (old_stats,cur_stats):
        d=defaultdict(set)
        for r in snapshot['current']:
            if r['team_slot']==0 and r['kind']=='overall':d[r['player_uid'],r['club_uid']].add(r['team_id'])
        maps.append(d)
    for c in result['clubs']:
        for r in c['rows']:
            u=r['player_uid']; key=(u,c['club_uid'])
            if len(a[u])!=1 or len(b[u])!=1:held['MISSING_OR_AMBIGUOUS_PLAYER']+=1;continue
            p,q=a[u][0],b[u][0]
            if type(q['uid']) is not int or q['uid']<=0:held['MISSING_NATIVE_UID']+=1;continue
            if p['uid']!=q['uid'] or not p['birth'] or p['birth']!=q['birth'] or p['name']!=q['name'] or q['name']!=r['player_name']:held['PLAYER_IDENTITY_MISMATCH']+=1;continue
            if maps[0][key]!={p['team']} or maps[1][key]!={q['team']} or p['team']!=q['team']:held['TEAM_MISMATCH']+=1;continue
            birth=dt.date.fromisoformat(q['birth'])
            rows.append(dict(uid=q['uid'],name=q['name'],club_uid=c['club_uid'],competition=c['plan']['reference'],position=q['position'],age_start=age(birth,start),age=age(birth,end),season=end.year,ca=q['ca'],pa=q['pa'],start_ca=p['ca'],start_pa=p['pa'],by_kind=r['by_kind'],combined=r['combined'],statistics_mode=MODE,write_authorized=False))
    if len({r['uid'] for r in rows})!=len(rows):raise ValueError('DUPLICATE_BOUND_UID')
    return rows,dict(held)

def run(old,cur,old_stats,cur_stats,calendar,clubs):
    verify_motor(); result=report(old_stats,cur_stats,calendar,clubs); rows,held=bind(result,old,cur,old_stats,cur_stats)
    return dict(status='OFFICIAL_MOTOR_REPLAY_ONLY',window=result['window'],baseline=result['baseline'],checkpoint=result['checkpoint'],statistical_candidates=sum(c['candidate_count'] for c in result['clubs']),identity_held=held,bound_rows=rows,preview=preview(rows),write_authorized=False,game_writes=0)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('old_players','cur_players','old_stats','cur_stats','calendar','output'):p.add_argument(name,type=Path)
    p.add_argument('club_reference',nargs='+');a=p.parse_args();load=lambda f:json.loads(f.read_text(encoding='utf-8-sig'))
    r=run(*(load(getattr(a,n)) for n in ('old_players','cur_players','old_stats','cur_stats','calendar')),[tuple(map(int,x.split(':'))) for x in a.club_reference])
    with a.output.open('x',encoding='utf-8') as f:json.dump(r,f,ensure_ascii=False,indent=2,allow_nan=False)
