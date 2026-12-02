"""Read official and control buckets for a sample, including their other teams. Read-only."""
import argparse, collections, hashlib, json, warnings
from pathlib import Path
import fmsave
FIELDS=('player_uid','player_name','kind','team_id','club_uid','club_name','team_slot','starts','substitute_appearances','minutes','rated_appearances','average_rating','goals','assists')
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p,clubs):
    before=sha(p)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        with fmsave.open(p,strict=True) as s:
            if s.info.game!='FM27' or s.info.build!='27.1.1+2511875' or not s.info.game_date:raise ValueError('Unexpected build or date')
            current=s.player_season_stats(); print('current',len(current),flush=True)
            history=s.player_season_history(); print('history',len(history),flush=True)
            ids={r.player_uid for rows in (current,history) for r in rows if r.club_uid in clubs and r.team_slot==0}
            def rows(source,extra=()):
                return [{k:str(getattr(r,k)) if k=='kind' else getattr(r,k) for k in (*FIELDS,*extra)} for r in source if r.player_uid in ids]
            out=dict(sha=before,game_date=str(s.info.game_date),build=s.info.build,clubs=sorted(clubs),current=rows(current),history=rows(history,('season_year','competition_reference')),warnings=dict(collections.Counter(w.category.__name__ for w in caught)),write_authorized=False,game_writes=0)
    if sha(p)!=before:raise ValueError('Save changed')
    return out
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('save',type=Path);p.add_argument('output',type=Path);p.add_argument('clubs',type=int,nargs='+');a=p.parse_args()
    if a.output.exists():p.error('New output required')
    result=read(a.save,set(a.clubs))
    with a.output.open('x') as f:json.dump(result,f,indent=2,ensure_ascii=False,allow_nan=False)
