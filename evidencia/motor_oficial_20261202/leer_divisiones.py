"""Read selected reference divisions for an offline comparison, not universal scope proof."""
import argparse,collections,hashlib,json,warnings
from pathlib import Path
import fmsave
FIELDS=('player_uid','player_name','kind','team_id','club_uid','club_name','team_slot','starts','substitute_appearances','minutes','rated_appearances','average_rating','goals','assists')
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p,selection=None):
    before=sha(p)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        with fmsave.open(p,strict=True) as s:
            if s.info.game!='FM27' or s.info.build!='27.1.1+2511875' or not s.info.game_date:raise ValueError('Unexpected build or date')
            if selection is None:
                groups=collections.defaultdict(set)
                for f in s.fixtures():
                    if (f.competition_id,f.season_start_year) not in ((51,2027),(293,2027),(124,2027),(124,2028)):continue
                    for side in ('home','away'):
                        if getattr(f,side+'_team_slot')==0:
                            uid=getattr(f,side+'_club_uid')
                            if uid:groups[f.competition_id,f.season_start_year].add(uid)
                if [len(groups[k]) for k in ((51,2027),(293,2027),(124,2027),(124,2028))]!=[20,12,20,20]:raise ValueError('Unexpected reference league shape')
                selection=sorted((u,c) for c,us in ((51,groups[51,2027]),(293,groups[293,2027]),(124,groups[124,2027]&groups[124,2028])) for u in us)
                if len({u for u,c in selection})!=len(selection):raise ValueError('Ambiguous clubs')
            clubs={u for u,c in selection};print('clubs',len(clubs),flush=True)
            current=s.player_season_stats();history=s.player_season_history();print('stats',len(current),len(history),flush=True)
            ids={r.player_uid for rows in (current,history) for r in rows if r.club_uid in clubs and r.team_slot==0}
            def rows(source,extra=()):return [{k:str(getattr(r,k)) if k=='kind' else getattr(r,k) for k in (*FIELDS,*extra)} for r in source if r.player_uid in ids]
            out=dict(sha=before,game_date=str(s.info.game_date),build=s.info.build,clubs=sorted(clubs),current=rows(current),history=rows(history,('season_year','competition_reference')),write_authorized=False,game_writes=0)
            with s._context.section('game_db'):
                players=[dict(reader=p.uid,uid=p.unique_id,birth=p.birth_date.isoformat() if p.birth_date else None,name=p.name,ca=p.ability.current,pa=p.ability.potential,team=p.team_id,position=p.natural_positions[0].upper() if p.natural_positions else None) for p in s.players() if p.uid in ids]
            meta=dict(sha=before,game_date=str(s.info.game_date),build=s.info.build,players=players);print('players',len(players),flush=True)
        out['warnings']=meta['warnings']=dict(collections.Counter(w.category.__name__ for w in caught))
    if sha(p)!=before:raise ValueError('Save changed')
    return selection,out,meta
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('old',type=Path);p.add_argument('current',type=Path);p.add_argument('out',type=Path);a=p.parse_args();a.out.mkdir(exist_ok=False)
    selection,curr,cp=read(a.current);_,old,op=read(a.old,selection)
    for name,obj in [('selection',selection),('current_stats',curr),('old_stats',old),('current_players',cp),('old_players',op)]:
        with (a.out/(name+'.json')).open('x') as f:json.dump(obj,f,ensure_ascii=False,allow_nan=False,separators=(',',':'))
