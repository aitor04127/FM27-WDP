"""Read all first-team league buckets for specified club UIDs. No game writes."""
import argparse, json, warnings, collections, hashlib
from pathlib import Path
import fmsave

def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1048576),b''):h.update(b)
    return h.hexdigest()

FIELDS=('player_uid','player_name','kind','team_id','club_uid','club_name','team_slot','starts','substitute_appearances','minutes','rated_appearances','average_rating','goals','assists')
def row(x,extra=()): return {k:str(getattr(x,k)) if k=='kind' else getattr(x,k) for k in (*FIELDS,*extra)}

def read(p,clubs):
    before=sha(p)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        with fmsave.open(p,strict=True) as s:
            if s.info.game!='FM27' or s.info.build!='27.1.1+2511875' or not s.info.game_date:raise ValueError('Build/fecha incompatible')
            current=[row(x) for x in s.player_season_stats() if str(x.kind)=='league' and x.club_uid in clubs and x.team_slot==0]
            print('current',len(current),flush=True)
            history=[row(x,('season_year','competition_reference')) for x in s.player_season_history() if str(x.kind)=='league' and x.club_uid in clubs and x.team_slot==0]
            print('history',len(history),flush=True)
            report=dict(sha=before,game_date=str(s.info.game_date),build=s.info.build,clubs=sorted(clubs),current=current,history=history,warnings=dict(collections.Counter(w.category.__name__ for w in caught)),write_authorized=False,game_writes=0)
    if sha(p)!=before:raise ValueError('Save changed')
    return report

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('save',type=Path);a.add_argument('output',type=Path);a.add_argument('clubs',type=int,nargs='+');x=a.parse_args()
    if x.output.exists() or x.output.suffix.lower()!='.json':a.error('New JSON output required')
    report=read(x.save,set(x.clubs))
    with x.output.open('x') as f:json.dump(report,f,indent=2,ensure_ascii=False,allow_nan=False)
