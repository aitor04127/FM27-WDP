"""Audit actual archived movers and their available evidence; never add overlapping totals."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
from diagnosticar_oficiales import OFFICIAL, checked


def unique(rows, key):
    groups=defaultdict(list)
    for r in rows:groups[r[key]].append(r)
    return {k:v[0] for k,v in groups.items() if type(k) is int and k>0 and len(v)==1}


def audit(old,cur,old_stats,cur_stats,dated_report):
    if (dated_report['origen'],dated_report['final'],dated_report['ventana'])!=(old['sha'],cur['sha'],[old['game_date'],cur['game_date']]) or dated_report.get('write_authorized') is not False:
        raise ValueError('DATED_REPORT_CHECKPOINT_MISMATCH')
    dated=dated_report['participacion_fechada_parcial']
    for p,s in ((old,old_stats),(cur,cur_stats)):
        if any(p[k]!=s[k] for k in ('sha','game_date','build')) or s.get('write_authorized') is not False:
            raise ValueError('CHECKPOINT_MISMATCH')
    if old['build']!=cur['build'] or old['sha']==cur['sha'] or dated.get('write_authorized') is not False:
        raise ValueError('INVALID_SOURCE')
    a,b=unique(old['players'],'uid'),unique(cur['players'],'uid')
    valid=[]
    for u in sorted(a.keys()&b.keys()):
        x,y=a[u],b[u]
        if not x['birth'] or not x['name'] or (x['birth'],x['name'])!=(y['birth'],y['name']):continue
        if x['team']!=y['team']:valid.append(u)
    sources=[]
    for snap,stats in ((old,old_stats),(cur,cur_stats)):
        by_reader=unique(snap['players'],'reader'); activity=defaultdict(set)
        for r in stats['current']+stats['history']:
            p=by_reader.get(r['player_uid'])
            if p is None or p['name']!=r['player_name'] or r['kind'] not in OFFICIAL or r['team_slot']!=0:continue
            try:t=checked(r)
            except (ValueError,TypeError,KeyError):continue
            if t['starts']+t['substitute_appearances']>0:
                activity[p['uid']].add((r['club_uid'],r['team_id']))
        sources.append(activity)
    date_rows=unique(dated['observed'],'uid')
    rows=[]
    for u in valid:
        x,y=a[u],b[u]; before,after=sources[0][u],sources[1][u]
        clubs={c for c,t in before|after}; obs=date_rows.get(u)
        rows.append(dict(uid=u,old_team=x['team'],current_team=y['team'],
                         both_team_ids_present=bool(x['team'] and y['team']),
                         clubs_with_bucket_activity=len(clubs),
                         old_team_activity_seen=any(t==x['team'] for c,t in before|after),
                         current_team_activity_seen=any(t==y['team'] for c,t in before|after),
                         dated_clubs=len(obs['clubs']) if obs else 0,
                         dated_minutes_lower_bound=obs['minutes'] if obs else None,
                         status='HELD_STINT_CHRONOLOGY_OR_COVERAGE_UNVERIFIED',write_authorized=False))
    return dict(bucket_activity_scope='ALL_ARCHIVED_ROWS_NOT_ANNUAL_TOTALS',status='MOBILITY_EVIDENCE_AUDIT_ONLY',baseline=old['sha'],checkpoint=cur['sha'],
                window=[old['game_date'],cur['game_date']],movers=len(rows),
                both_team_ids_present=sum(r['both_team_ids_present'] for r in rows),
                multi_club_bucket_evidence=sum(r['clubs_with_bucket_activity']>1 for r in rows),
                both_endpoint_team_activity_seen=sum(r['old_team_activity_seen'] and r['current_team_activity_seen'] for r in rows),
                movers_with_dated_minutes=sum(r['dated_minutes_lower_bound'] is not None for r in rows),
                movers_with_multiple_dated_clubs=sum(r['dated_clubs']>1 for r in rows),
                annual_stints_verified=0,rows=rows,write_authorized=False,game_writes=0)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--snapshots',type=Path,required=True);p.add_argument('--dated-report',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();load=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
    old,cur,os,cs=(load(a.snapshots/(n+'.json')) for n in ('old_players','current_players','old_stats','current_stats'))
    dated=load(a.dated_report)
    r=audit(old,cur,os,cs,dated)
    with a.output.open('x',encoding='utf-8') as f:json.dump(r,f,ensure_ascii=False,indent=2,allow_nan=False)
    print(json.dumps({k:v for k,v in r.items() if k!='rows'},indent=2))

if __name__=='__main__':main()
