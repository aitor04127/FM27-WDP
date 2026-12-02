"""Compare sampled league aggregates without claiming a rolling-year statistic."""
import collections
import json
from pathlib import Path

FIELDS=('starts','substitute_appearances','minutes','rated_appearances','average_rating','goals','assists')
def signature(r):return tuple(r[k] for k in FIELDS)
def index(rows,keys):
    counts=collections.Counter(tuple(x[k] for k in keys) for x in rows)
    return {tuple(x[k] for k in keys):x for x in rows if counts[tuple(x[k] for k in keys)]==1}

def compare(a,b,calendar):
    if a['game_date']!='2027-06-21' or b['game_date']!='2028-06-21' or b['sha']!=calendar['sha'] or a['sha']==b['sha'] or a['build']!=b['build'] or b['build']!=calendar['build']:
        raise ValueError('Unexpected evidence pair')
    keys=('player_uid','team_id','season_year','competition_reference')
    x=index(a['history']['examples'],keys);y=index(b['history']['examples'],keys);common=x.keys()&y.keys()
    now=index(a['current']['examples'],('player_uid','team_id'))
    hist=index([r for r in b['history']['examples'] if r['season_year']==2026],('player_uid','team_id'))
    promoted=[now[k]['player_uid'] for k in sorted(now.keys()&hist.keys()) if signature(now[k])==signature(hist[k])]
    group=[g for g in calendar['groups'] if g['competition']==124 and g['season']==2027]
    if len(group)!=1 or not group[0]['double_round_robin_shape'] or group[0]['played']!=group[0]['fixtures']:raise ValueError('Unexpected Brazilian calendar')
    maximum=2*(group[0]['teams']-1)
    exceed=[dict(player_uid=r['player_uid'],player_name=r['player_name'],appearances=r['starts']+r['substitute_appearances']) for r in b['history']['examples'] if r['competition_reference']==124 and r['season_year']==2027 and r['starts']+r['substitute_appearances']>maximum]
    return dict(status='SAMPLE_EVIDENCE_NOT_ANNUAL_STATS',baseline=a['sha'],checkpoint=b['sha'],common_archive_rows=len(common),identical_common_archive_rows=sum(signature(x[k])==signature(y[k]) for k in common),current_to_archive_sample_matches=len(promoted),current_to_archive_player_uids=promoted,brazil_candidate_max_matches=maximum,brazil_sample_exceeding_limit=exceed,annual_stats_verified=False,division_verified=False,write_authorized=False,game_writes=0)

if __name__=='__main__':
    folder=Path(__file__).resolve().parent
    a=json.loads((folder/'estadisticas_girona_2027.json').read_text());b=json.loads((folder/'estadisticas_girona_2028.json').read_text());c=json.loads((folder.parent/'fases_periodos_20261202/Girona_2028.json').read_text())
    with (folder/'contraste_estadistico.json').open('x') as out:json.dump(compare(a,b,c),out,indent=2,ensure_ascii=False,allow_nan=False)
