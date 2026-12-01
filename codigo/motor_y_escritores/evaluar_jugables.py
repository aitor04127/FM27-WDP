"""WDP 0.9.59: experimental scoped preview for the exact Girona checkpoint.
Read-only. User-declared scope; no live identity, season closure or writes.
"""
import argparse, collections, datetime as dt, json
from pathlib import Path
from comparar import SAVES
from extraer_temporada import read_save, unique, sha, verify_motor, prepare, date, age
from cobertura_mundial import active, valid_row
from contrastar_historial import reader_index
from ligas_jugables import catalog, read_catalog_metadata
from auditar_avanzado import enrich
from calibrar import audit as calibrate

# Internal IDs local to the verified checkpoint, not global database IDs.
SCOPE={0:('Belgica - Primera Division',18),7:('Premier League',20),8:('Championship',24),11:('Ligue 1',18),16:('Bundesliga',18),20:('Eredivisie',18),22:('Serie A',20),45:('Liga Portugal',18),51:('LaLiga',20),52:('LaLiga 2',22),6026:('Primera Federacion grupo 1',20),6027:('Primera Federacion grupo 2',20),**{6400+i:(f'Segunda Federacion grupo {i+1}',18) for i in range(5)}}

def regular_core(fixtures, n, start, end):
    """Complete directed round-robin in the observed interval, not proof of official closure."""
    fs=[f for f in fixtures if f.get('date') and start<=date(f['date'])<=end]
    if not fs or any(f.get('played') is not True for f in fs):return set(), 'unplayed_or_missing'
    pairs=collections.Counter((f['home'],f['away']) for f in fs if type(f.get('home')) is int and type(f.get('away')) is int and f['home']>=0 and f['away']>=0 and f['home']!=f['away'])
    members={t for p in pairs for t in p}
    core={t for t in members if sum((t,u) in pairs and (u,t) in pairs for u in members if u!=t)>=n-1}
    if len(core)!=n or any((a,b) not in pairs for a in core for b in core if a!=b):return set(),'round_robin_ambiguous'
    return core,'observed_regular_round_robin'

def scope_members(cur, inventory, start, end, scope=SCOPE):
    groups=collections.defaultdict(list)
    for f in cur['fixtures']:groups[f.get('comp'),f.get('season')].append(f)
    lookup={r['key']:r for r in inventory}; members=collections.defaultdict(set); diagnostics={}
    for c,(label,n) in scope.items():
        key=f'{c}:2027'; row=lookup.get(key); core,reason=regular_core(groups[c,2027],n,start,end)
        if not row:core=set();reason='catalog_missing'
        elif core:
            table_sets=[{t['team'] for t in tb['teams']} for tb in row['table_candidates'] if tb['team_count']==n and all(t['played']==2*(n-1) for t in tb['teams'])]
            if table_sets and any(s!=core for s in table_sets):core=set();reason='table_conflict'
            elif table_sets:reason='round_robin_and_table'
            # Require all regular teams to have exactly one named club mapping.
            if core and any(len(t['clubs'])!=1 for t in row['teams'] if t['team'] in core):core=set();reason='club_mapping_ambiguous'
        for t in core:members[t].add(c)
        diagnostics[c]=dict(label=label,expected_teams=n,regular_teams=len(core),status=reason,excluded_fixture_teams=sorted({t['team'] for t in row['teams']}-core) if row else [],season_closure_verified=False)
    return members,diagnostics

def preview_rows(old,cur,members,diagnostics,original):
    start,end=map(date,(old['game_date'],cur['game_date']))
    prev,now=unique(old['players']),unique(cur['players']); ix=reader_index(now); by=collections.defaultdict(list)
    for r in cur['league']:
        u=ix.get(r['reader'])
        if u is not None and active(r):by[u].append(r)
    # Preserve the old major injury protection. No experimental medical penalty.
    injured={i['reader'] for i in cur['injuries'] if i['reader'] is not None and (i['date'] is None or start<=date(i['date'])<=end) and i['severity'] in ('MAJOR','UNKNOWN',None)}
    old_ids={r['uid'] for r in original['rows']}; counts=collections.Counter(); per=collections.defaultdict(collections.Counter); rows=[]
    for u,p in now.items():
        rs=by[u]; opts=members.get(p['team'],set()); c=next(iter(opts)) if len(opts)==1 else None
        if not opts:status='outside_regular_roster_or_unresolved'
        elif c is None:status='ambiguous_roster'
        elif u not in prev or prev[u]['birth']!=p['birth']:status='missing_baseline'
        elif not p['position']:status='missing_position'
        elif len(rs)!=1:status='multiple_rows' if rs else 'no_active_row'
        elif rs[0]['team']!=p['team'] or rs[0]['slot']!=0:status='team_or_slot_mismatch'
        elif not valid_row(rs[0]):status='invalid_or_insufficient_sample'
        elif 'played_by_team' not in diagnostics[c] and rs[0]['apps']>2*(diagnostics[c]['expected_teams']-1):status='invalid_or_insufficient_sample'
        elif 'played_by_team' in diagnostics[c] and (rs[0]['apps']>diagnostics[c]['played_by_team'].get(p['team'],0) or rs[0]['minutes']>90*diagnostics[c]['played_by_team'].get(p['team'],0)):status='active_sample_exceeds_observed_matches'
        else:
            r=rs[0]; b=date(p['birth']); prior=prev[u]; status='original_candidate' if u in old_ids else 'recovered_candidate'
            rows.append(dict(uid=u,name=p['name'],birth=p['birth'],ca=p['ca'],pa=p['pa'],start_ca=prior['ca'],age=age(b,end),age_start=age(b,start),position=p['position'],season=end.year,competition=c,season_start=2027,fixture_count=diagnostics[c]['played_by_team'].get(p['team'],0) if 'played_by_team' in diagnostics[c] else 2*(diagnostics[c]['expected_teams']-1),league_rating=r['rating'],league_matches=r['rated'],league_minutes=r['minutes'],goals90=r['goals']*90/r['minutes'],assists90=r['assists']*90/r['minutes'],advanced=r['advanced'],major_injury=p['reader'] in injured,prior_comparable=[],competition_confirmed=False,season_closed=False,identity_verified=False,write_authorized=False))
        counts[status]+=1
        if c is not None:per[c][status]+=1
    assert sum(counts.values())==len(now)
    return dict(rows=rows,inactivity_candidates=[]),dict(exclusive_statuses=dict(counts),by_competition={str(c):dict(per[c]) for c in diagnostics},candidate_count=len(rows),undecoded_or_invalid=len(cur['players'])-len(now),write_authorized=False)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder',type=Path);a=p.parse_args();verify_motor()
    refs=[SAVES[0],SAVES[2]]; paths=[a.folder/r[0] for r in refs]
    for path,ref in zip(paths,refs):
        if not path.is_file() or sha(path)!=ref[1]:raise ValueError('Referencia incorrecta: '+path.name)
    old=read_save(paths[0],False);cur=read_save(paths[1],True)
    for s,ref in zip((old,cur),refs):
        if (s['sha'],s['game_date'],len(s['players']))!=(ref[1],ref[2],ref[3]):raise ValueError('Estado incompatible')
    original,_,report=prepare(old,cur); tables,teams,comps,w=read_catalog_metadata(paths[1]);start,end=map(date,(old['game_date'],cur['game_date']))
    inventory=catalog(cur,tables,teams,comps,original,start,end)
    members,diagnostics=scope_members(cur,inventory,start,end)
    data,coverage=preview_rows(old,cur,members,diagnostics,original)
    print('Evaluando ligas masculinas seleccionadas en modo experimental...',flush=True)
    experiment=calibrate(enrich(data,old,cur))
    for path,ref in zip(paths,refs):
        if sha(path)!=ref[1]:raise ValueError('Guardado modificado durante lectura')
    result=dict(schema=1,tool='WDP 0.9.59 preview playable',extraction=report,scope_source='user screenshots, male only, exact checkpoint',scope_status='USER_DECLARED_EXPERIMENTAL',competitions=diagnostics,coverage=coverage,experiment=experiment,metadata_warnings=w,automatic_playable_detection=False,playable_mode_verified=False,native_save_identity_verified=False,season_closure_verified=False,write_authorized=False,limitations=['No female settings supplied; not evaluated yet.','Regular schedule corroboration is not official season closure; player rows lack explicit competition ID.','No automatic mode detection; local checkpoint IDs only.','No merging transfers, youth slots, or inactivity; historical and advanced medical weights disabled.','Advanced metric weighting is counterfactual only. No game or mod writes.'])
    out=Path(__file__).resolve().parent/('evaluacion_jugable_'+dt.datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json')
    with out.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)
    print('Informe creado:',out,flush=True)
if __name__=='__main__':main()
