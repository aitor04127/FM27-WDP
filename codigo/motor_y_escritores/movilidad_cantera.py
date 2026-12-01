"""WDP 0.9.66: audit mobility, linked squads and new identities; isolated read-only previews."""
import argparse, collections, datetime as dt, json, statistics
from pathlib import Path
from comparar import SAVES
from extraer_temporada import read_save, unique, sha, verify_motor, prepare, date, age
from contrastar_historial import reader_index, archive_read, signature
from cobertura_mundial import active, valid_row
from ligas_jugables import catalog, read_catalog_metadata
from evaluar_jugables import scope_members, preview_rows
from recuperar_jugables import recovered, decisions, TIER
from auditar_avanzado import enrich
from motor_comparativo import role, valid
from motor_inteligencia import benchmark
from motor_avanzado import enhanced, evaluate, METRICS
from motor_equilibrio import stats
from calibrar import bounded


def team_key(teams, t):
    entries=teams.get(t,[])
    if len(entries)!=1:return None
    e=entries[0]; c,s=e.get('club_uid'),e.get('slot')
    return (c,s) if type(c) is int and c>0 and type(s) is int and s>=0 else None


def scope_links(teams,members):
    """Direct regular teams and other slots of unambiguously mapped clubs.
    Related slots are audit-only, not automatically a male playable competition."""
    clubs=collections.defaultdict(set)
    for t,cs in members.items():
        k=team_key(teams,t)
        if k and len(cs)==1:clubs[k[0]].add(next(iter(cs)))
    out={}
    for t in teams:
        k=team_key(teams,t)
        if t in members or not k or k[1]==0:continue
        cs=clubs.get(k[0],set())
        if len(cs)==1:out[t]=next(iter(cs))
    return out


def identity_status(p, prev, raw_old):
    q=prev.get(p['uid'])
    if q is not None:return 'matched' if p['birth']==q['birth'] else 'birth_conflict'
    return 'baseline_unresolved' if p['uid'] in raw_old else 'new_uid_observed'


def active_candidate(p,q,r,members,diagnostics,injured,start,end):
    """One single first-team active row, selected competition, no merging.
    Start CA required, both roster and played team in declared scope; no new UID preview."""
    opts=members.get(r.get('team'),set()); now=members.get(p.get('team'),set())
    if len(opts)!=1 or len(now)!=1 or not q or q['birth']!=p['birth']:return None
    c=next(iter(opts)); n=2*(diagnostics[c]['expected_teams']-1)
    if r.get('slot')!=0 or not valid_row(r) or r['apps']>n or r['minutes']>n*90 or not p.get('position') or role(q.get('position'))!=role(p['position']):return None
    b=date(p['birth']); a=age(b,start)
    if not 14<=a<=65:return None
    row=dict(uid=p['uid'],name=p['name'],birth=p['birth'],ca=p['ca'],pa=p['pa'],start_ca=q['ca'],start_pa=q['pa'],baseline_pa_verified=True,age=age(b,end),age_start=a,position=p['position'],season=end.year,competition=c,season_start=2027,fixture_count=n,league_rating=r['rating'],league_matches=r['rated'],league_minutes=r['minutes'],goals90=r['goals']*90/r['minutes'],assists90=r['assists']*90/r['minutes'],advanced={},advanced_verified=False,major_injury=p['reader'] in injured,prior_comparable=[],competition_confirmed=False,season_closed=False,identity_verified=False,write_authorized=False,source='mobility_active_unverified')
    return row if valid(row) else None


def audit(old,cur,old_teams,teams,members,diagnostics,archive,base_rows):
    prev,now=unique(old['players']),unique(cur['players']); ix=reader_index(now); ox=reader_index(prev)
    raw_old={p['uid'] for p in old['players']}; start,end=map(date,(old['game_date'],cur['game_date']))
    links=scope_links(teams,members); by=collections.defaultdict(list); hist=collections.defaultdict(list)
    for r in cur['league']:
        u=ix.get(r['reader'])
        if u is not None and active(r):by[u].append(r)
    for r in archive:
        u=ix.get(r['reader'])
        if u is not None and r.get('year')==2027 and active(r):hist[u].append(r)
    injured={i['reader'] for i in cur['injuries'] if i['reader'] is not None and (i['date'] is None or start<=date(i['date'])<=end) and i['severity'] in ('MAJOR','UNKNOWN',None)}
    already={x['uid'] for x in base_rows}; counts=collections.Counter(); flags=collections.Counter(); examples=collections.defaultdict(list); candidates=[]
    for u,p in now.items():
        t=p['team']; opts=members.get(t,set()); rs=by[u]; hs=hist[u]
        scoped=[r for r in rs if len(members.get(r.get('team'),set()))==1]
        scoped_h=[r for r in hs if len(members.get(r.get('team'),set()))==1 and r.get('comp') in members[r['team']]]
        if len(opts)>1:bucket='ambiguous_regular_team'
        elif len(opts)==1:bucket='regular_roster'
        elif t in links:bucket='linked_nonregular_slot'
        elif scoped or scoped_h:bucket='outside_roster_scoped_activity'
        else:continue
        counts[bucket]+=1
        # Never inspect individual nonregular slots without evidence in a selected men's league.
        if bucket=='linked_nonregular_slot' and not (scoped or scoped_h):
            flags['linked_slot_without_male_league_evidence']+=1
            continue
        status=identity_status(p,prev,raw_old); q=prev.get(u) if status=='matched' else None
        if ix.get(p['reader'])!=u or (q is not None and ox.get(q['reader'])!=u):status='reader_identity_ambiguous';q=None
        a=age(date(p['birth']),end); f=[status]
        if a<=19:f.append('age_u20')
        if status=='new_uid_observed' and a<=19:f.append('young_new_uid_not_confirmed_regen')
        k=team_key(teams,t); pk=team_key(old_teams,q['team']) if q else None
        if q and pk and k and pk!=k:f.append('club_changed_between_snapshots' if pk[0]!=k[0] else 'slot_changed_between_snapshots')
        if any(r['team']!=t for r in scoped):f.append('other_scoped_team_activity_not_confirmed_loan')
        if len(rs)>1:f.append('multiple_active_league_rows_held')
        if scoped_h:f.append('scoped_archive_unverified')
        if u in already:f.append('existing_candidate')
        if any(valid_row(r) for r in scoped):f.append('active_scoped_sample_sufficient')
        if bucket=='regular_roster' and u not in already and q and len(rs)==1 and len(scoped)==1 and rs[0]['team']!=t:
            # Never accept archived competing activity, which could represent a different stint or duplicate.
            if hs:f.append('archive_overlap_held')
            else:
                x=active_candidate(p,q,rs[0],members,diagnostics,injured,start,end)
                if x is not None:candidates.append(x);f.append('isolated_mobility_preview_candidate')
        flags.update(f)
        item=dict(uid=u,name=p['name'],age=a,ca=p['ca'],pa=p['pa'],start_ca=q['ca'] if q else None,roster=bucket,current_team=t,current_team_key=k,prior_team_key=pk,active_scoped_rows=[{key:r.get(key) for key in ('team','slot','rated','minutes','rating')} for r in scoped][:8],archive_scoped_rows=len(scoped_h),flags=f,loan_verified=False,regen_verified=False,write_authorized=False)
        for label in f:
            if label in ('matched','age_u20','existing_candidate') or len(examples[label])>=12:continue
            examples[label].append(item)
        if bucket!='regular_roster' and len(examples[bucket])<12:examples[bucket].append(item)
    return dict(roster_categories=dict(counts),overlapping_flags=dict(flags),linked_team_count=len(links),examples=dict(examples),write_authorized=False),candidates


def isolated_previews(base,candidates):
    """Do not add mobility candidates to peer pools or modify existing proposals."""
    groups=collections.defaultdict(list); comps=collections.defaultdict(list);tiers=collections.defaultdict(list)
    for x in base:
        if not valid(x) or not 14<=x['age_start']<=65:continue
        c=x['competition']; pos=role(x['position']);groups[c,pos].append(x);comps[c].append(x)
        if c in TIER:tiers[TIER[c],pos].append(x)
    seen={x['uid'] for x in base}; out=[];held=collections.Counter()
    for x in candidates:
        if x['uid'] in seen:raise ValueError('duplicate uid')
        seen.add(x['uid']); c=x['competition'];pos=role(x['position']);g=groups[c,pos];mode='local'
        b=benchmark(x,g) if len(comps[c])>=40 else None
        if b is None and c in TIER and len(comps[c])>=40:g=tiers[TIER[c],pos];b=benchmark(x,g);mode='same_tier'
        if b is None:held[str(c)]+=1;continue
        e=enhanced(x,g,b);e['performance_percentile']=bounded(b['performance_percentile'],e['advanced_percentiles'],METRICS.get(pos,{}))
        strength=statistics.median(p['start_ca'] for p in comps[c]); y=evaluate(x,e,strength)
        out.append(dict(uid=x['uid'],name=x['name'],competition=c,peer_mode=mode,peer_count=b['peer_count'],**y))
    return dict(candidates=len(candidates),evaluated=len(out),held_by_competition=dict(held),metrics=stats(out) if out else None,examples=sorted(out,key=lambda r:(-abs(r['delta_pa']),r['uid']))[:25],existing_proposals_modified=0,write_authorized=False)


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('folder',type=Path);args=parser.parse_args();verify_motor()
    refs=[SAVES[0],SAVES[2]]; paths=[args.folder/r[0] for r in refs]
    for path,ref in zip(paths,refs):
        if not path.is_file() or sha(path)!=ref[1]:raise ValueError('Referencia incorrecta: '+path.name)
    old=read_save(paths[0],True);cur=read_save(paths[1],True)
    for state,ref in zip((old,cur),refs):
        if (state['sha'],state['game_date'],len(state['players']))!=(ref[1],ref[2],ref[3]):raise ValueError('Estado incompatible')
    original,_,report=prepare(old,cur);tables,teams,comps,w=read_catalog_metadata(paths[1]);_,old_teams,_,ow=read_catalog_metadata(paths[0]);start,end=map(date,(old['game_date'],cur['game_date']))
    inventory=catalog(cur,tables,teams,comps,original,start,end);members,diagnostics=scope_members(cur,inventory,start,end)
    data,coverage=preview_rows(old,cur,members,diagnostics,original);archive,hw=archive_read(paths[1]);extra,ac=recovered(old,cur,archive,members,diagnostics,data['rows']);base=enrich({'rows':data['rows']+extra},old,cur)['rows']
    print('Auditando movilidad, otros equipos vinculados y nuevas identidades...',flush=True)
    cohort,candidates=audit(old,cur,old_teams,teams,members,diagnostics,archive,base)
    result=dict(schema=1,tool='WDP 0.9.66 mobility and youth audit',scope='male playable only, user declared, exact checkpoint; linked squads audit only',extraction=report,coverage=coverage,archive_candidates=ac,cohorts=cohort,isolated_preview=isolated_previews(base,candidates),warnings=dict(metadata=w,old_metadata=ow,archive=hw),automatic_playable_detection=False,season_closure_verified=False,native_save_identity_verified=False,write_authorized=False,limitations=['New UID is not verified regen; endpoint club movement is not verified transfer or loan.','Linked slots are not verified youth, reserve, gender or playable competition; aggregate only without selected male league evidence.','No merging multiple active or overlapping archive rows; no new UID PA proposal without start CA.','Isolated active mobility previews use single scoped playing-team record, current scoped roster, known baseline and fixed original peer pool; no historical or medical adjustments.','No game or mod writes.'])
    for path,ref in zip(paths,refs):
        if sha(path)!=ref[1]:raise ValueError('Guardado modificado durante lectura')
    out=Path(__file__).resolve().parent/('movilidad_cantera_'+dt.datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json')
    with out.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)
    print('Informe creado:',out,flush=True)
if __name__=='__main__':main()
