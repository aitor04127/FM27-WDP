"""0.9.56: corroboracion cruzada de historia deportiva, solo lectura."""
import argparse, collections, datetime as dt, json, warnings
from pathlib import Path
from comparar import SAVES
from extraer_temporada import read_save, unique, sha, verify_motor, num

def reader_index(players):
    counts=collections.Counter(p['reader'] for p in players.values())
    return {p['reader']:u for u,p in players.items() if counts[p['reader']]==1 and p['reader'] is not None}

def signature(row):
    # A rated appearance is not necessarily a total appearance.
    m,n,g,a=(row.get(k) for k in ('minutes','rated','goals','assists'))
    v=row.get('rating')
    if not all(type(x) is int and x>=0 for x in (m,n,g,a)) or m<900 or n<15 or not num(v) or not 1<=v<=10:
        return None
    return (m,n,g,a,v)

def audit(old,cur,archive_rows):
    p,q=unique(old['players']),unique(cur['players'])
    common={u for u in p.keys()&q.keys() if p[u]['birth']==q[u]['birth']}
    ix,iy=reader_index(p),reader_index(q)
    baseline=collections.defaultdict(list); archive=collections.defaultdict(list)
    for row in old['league']:
        u=ix.get(row['reader'])
        if u in common and row['team'] is not None and signature(row) is not None:
            baseline[u,row['team']].append(row)
    for row in archive_rows:
        u=iy.get(row['reader'])
        if u in common and row['team'] is not None and signature(row) is not None:
            archive[u,row['team']].append(row)
    counts=collections.Counter(); by_year=collections.Counter(); by_comp=collections.Counter()
    matched_players=set(); eligible_players=set(); samples=[]; failures=[]
    for key,rs in sorted(baseline.items()):
        u,team=key; eligible_players.add(u)
        counts['eligible_player_team_pairs']+=1
        # Do not silently combine distinct team rows or accept duplicates as independent proof.
        if len(rs)!=1:
            counts['ambiguous_baseline_rows']+=1; continue
        a=rs[0]; sig=signature(a); candidates=archive.get(key,[])
        matches=[b for b in candidates if signature(b)[:4]==sig[:4] and abs(b['rating']-sig[4])<=0.005000001]
        if len(matches)==1:
            b=matches[0]
            counts['unique_crossmatches']+=1; matched_players.add(u)
            by_year[str(b['year'])]+=1
            by_comp[str(b['comp'])]+=1
            if len(samples)<20 or u==16202373:
                samples.append(dict(uid=u,name=q[u]['name'],team=team,candidate_year=b['year'],candidate_competition=b['comp'],baseline={k:a[k] for k in ('minutes','rated','goals','assists','rating')},archive={k:b[k] for k in ('minutes','rated','goals','assists','rating')}))
        elif len(matches)>1:
            counts['ambiguous_archive_matches']+=1
        else:
            counts['no_archive_match' if candidates else 'no_archive_candidate']+=1
            if len(failures)<15:
                failures.append(dict(uid=u,name=q[u]['name'],team=team,candidate_count=len(candidates)))
    return dict(counts=dict(counts),unique_common_players=len(common),eligible_unique_players=len(eligible_players),crossmatched_unique_players=len(matched_players),candidate_year_counts=dict(by_year),candidate_competition_counts=dict(by_comp),samples=samples,unmatched_examples=failures,year_semantics_verified=False,competition_mapping_verified=False,prior_history_enabled=False,write_authorized=False)

def archive_read(path):
    import fmsave
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter('always')
        with fmsave.open(path,strict=True) as s:
            rows=[dict(reader=r.player_uid,team=r.team_id,year=r.season_year,comp=r.competition_reference,minutes=r.minutes,rated=r.rated_appearances,goals=r.goals,assists=r.assists,rating=r.average_rating) for r in s.player_season_history() if r.kind.name=='LEAGUE']
    return rows,dict(collections.Counter(x.category.__name__ for x in w))

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('folder',type=Path);args=parser.parse_args()
    verify_motor()
    refs=[SAVES[0],SAVES[2]]
    paths=[args.folder/x[0] for x in refs]
    for path,ref in zip(paths,refs):
        if not path.is_file() or sha(path)!=ref[1]:raise ValueError('Referencia incorrecta: '+path.name)
    old=read_save(paths[0],True);cur=read_save(paths[1],False)
    for state,ref in zip((old,cur),refs):
        if (state['sha'],state['game_date'],len(state['players']))!=(ref[1],ref[2],ref[3]):raise ValueError('Estado incompatible')
    print('Contrastando registros historicos con el guardado anterior...',flush=True)
    rows,w=archive_read(paths[1])
    result=audit(old,cur,rows)
    for path,ref in zip(paths,refs):
        if sha(path)!=ref[1]:raise ValueError('Guardado modificado durante lectura')
    out=Path(__file__).resolve().parent/('contraste_historial_'+dt.datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json')
    with out.open('x',encoding='utf-8') as f:
        json.dump(dict(schema=1,tool='WDP 0.9.56 contraste',baseline=old['sha'],checkpoint=cur['sha'],audit=result,warnings=dict(baseline=old['warnings'],current=cur['warnings'],archive=w),write_authorized=False,native_save_identity_verified=False,season_closure_verified=False,limitations=['Matching reader values is corroboration, not independent proof of decoding.','Same player, team, minutes, rated appearances, goals, assists and rating required.','No automatic merging of transfers or duplicate rows.','No proposals or game writes.']),f,ensure_ascii=False,indent=2,allow_nan=False)
    print('Informe creado:',out,flush=True)
if __name__=='__main__':main()
