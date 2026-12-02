"""Capture first-team fixtures for named club UIDs, with immutable save fingerprint."""
import argparse, collections, json, warnings, hashlib
from pathlib import Path
import fmsave

def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def capture(p,clubs):
    before=digest(p)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        with fmsave.open(p,strict=True) as s:
            if s.info.game!='FM27' or s.info.build!='27.1.1+2511875' or not s.info.game_date:raise ValueError('Build or date unsupported')
            rows=[]
            for f in s.fixtures():
                for own,other in [('home','away'),('away','home')]:
                    if getattr(f,own+'_club_uid') in clubs and getattr(f,own+'_team_slot')==0:
                        rows.append(dict(club_uid=getattr(f,own+'_club_uid'),team=getattr(f,own+'_team_id'),opponent=getattr(f,other+'_team_id'),home=own=='home',stage=f.stage_id,competition=f.competition_id,season=f.season_start_year,date=str(f.date) if f.date else None,played=f.played))
            report=dict(sha=before,game_date=str(s.info.game_date),build=s.info.build,clubs=sorted(clubs),fixtures=rows,warnings=dict(collections.Counter(w.category.__name__ for w in caught)),write_authorized=False,game_writes=0)
    if digest(p)!=before:raise ValueError('Save changed')
    return report

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('save',type=Path);parser.add_argument('out',type=Path);parser.add_argument('clubs',nargs='+',type=int);a=parser.parse_args()
    if a.out.exists():parser.error('New output required')
    r=capture(a.save,set(a.clubs))
    with a.out.open('x',encoding='utf-8') as f:json.dump(r,f,ensure_ascii=False,indent=2,allow_nan=False)
    print(len(r['fixtures']),flush=True)
