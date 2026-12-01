"""WDP 0.9.57: audit coverage and historical overlap, offline, no proposals or game writes."""
import argparse, collections, datetime as dt, json
from pathlib import Path
from comparar import SAVES
from extraer_temporada import read_save, unique, sha, verify_motor, prepare, num, date, age
from contrastar_historial import reader_index, signature, archive_read

UNKNOWN_COMP={None,65535,-1} # 65535 is a suspected sentinel; never group it as a league.

def valid_row(r):
    return (signature(r) is not None and type(r.get('apps')) is int and r['apps']>=r['rated'] and type(r.get('team')) is int and r['team']>0)

def active(r):
    return any(num(r.get(k)) and r[k]>0 for k in ('apps','minutes','rated'))

def fixture_candidates(cur,start,end):
    groups=collections.defaultdict(list); out=collections.defaultdict(list)
    for f in cur['fixtures']:
        if f['comp'] not in UNKNOWN_COMP and f['season'] is not None:
            groups[f['comp'],f['season']].append(f)
    for (comp,season),fs in groups.items():
        if not fs or any(not f['date'] for f in fs):continue
        dates=[date(f['date']) for f in fs]
        if max(dates)<start or min(dates)>end:continue
        counts=collections.Counter(t for f in fs if start<=date(f['date'])<=end and f['played'] is True for t in (f['home'],f['away']) if t is not None)
        for t,n in counts.items():out[t].append((comp,season,n))
    return out

def history_matches(old,cur,archive):
    p,q=unique(old['players']),unique(cur['players']); ix,iy=reader_index(p),reader_index(q)
    common={u for u in p.keys()&q.keys() if p[u]['birth']==q[u]['birth']}
    prev=collections.defaultdict(list); hist=collections.defaultdict(list)
    for r in old['league']:
        u=ix.get(r['reader'])
        if u in common and r.get('team') is not None and signature(r) is not None:prev[u,r['team']].append(r)
    for r in archive:
        u=iy.get(r['reader'])
        if u in common and r.get('team') is not None and signature(r) is not None:hist[u,r['team']].append(r)
    result=collections.defaultdict(list)
    for (u,t),rows in prev.items():
        if len(rows)!=1:continue
        a=signature(rows[0]); matches=[r for r in hist[u,t] if signature(r)[:4]==a[:4] and abs(r['rating']-a[4])<=.005000001]
        if len(matches)==1:result[u].append(matches[0])
    return result

def audit(old,cur,archive,prepared):
    p,q=unique(old['players']),unique(cur['players']); idx=reader_index(q)
    common={u for u in p.keys()&q.keys() if p[u]['birth']==q[u]['birth']}
    by=collections.defaultdict(list)
    for r in cur['league']:
        u=idx.get(r['reader'])
        if u is not None:by[u].append(r)
    cands=fixture_candidates(cur,date(old['game_date']),date(cur['game_date']))
    original={r['uid']:r for r in prepared['rows']}; hist=history_matches(old,cur,archive)
    counts=collections.Counter(); flags=collections.Counter(); recovery=collections.Counter(); history=collections.Counter(); examples=collections.defaultdict(list); trend=[]
    for u,x in sorted(q.items()):
        rs=[r for r in by[u] if active(r)]; vr=[r for r in rs if valid_row(r)]
        if u not in common:flags['no_baseline_identity']+=1
        if len(rs)>1:flags['multiple_active_league_rows']+=1
        if any(r.get('slot')!=0 or r.get('team')!=x.get('team') for r in vr):flags['valid_row_outside_current_first_team']+=1
        if not rs:
            activity=cur['activity'].get(x['reader'],cur['activity'].get(str(x['reader']),[]))
            if activity and all(v==[0,0] for v in activity):flags['explicit_zero_observed_activity_not_verified']+=1
            if any(isinstance(v,(list,tuple)) and any(num(k) and k>0 for k in v) for v in activity):flags['positive_other_official_activity_possible']+=1
        if u in original:status='original_comparative_candidate'
        elif not rs:status='no_active_league_row'
        elif not vr:status='no_valid_league_sample'
        elif u not in common:status='valid_sample_no_baseline'
        elif not x.get('position'):status='valid_sample_no_position'
        elif not 14<=age(date(x['birth']),date(old['game_date']))<=65:status='valid_sample_age_outside_model'
        elif len(rs)>1:status='valid_sample_multiple_rows_need_attribution'
        elif vr[0].get('slot')!=0 or vr[0].get('team')!=x.get('team'):status='valid_sample_other_team_or_slot'
        else:status='valid_sample_calendar_or_other_gate'
        counts[status]+=1
        if status.startswith('valid_sample'):
            opts=[(r,[o for o in cands[r['team']] if o[2]>=r['apps']]) for r in vr]
            match='unique_observed_fixture_candidate' if len(opts)==1 and len(opts[0][1])==1 else 'multiple_or_no_fixture_candidates'
            recovery[status+' / '+match]+=1
            if len(examples[status])<5:examples[status].append(dict(uid=u,name=x['name'],active_rows=len(rs),valid_rows=len(vr),rows=[dict(team=r['team'],slot=r.get('slot'),minutes=r['minutes'],rated=r['rated'],rating=r['rating'],fixture_candidates=o) for r,o in opts[:5]]))
        if u in original:
            row=original[u]; matches=hist.get(u,[])
            if not matches:h='no_crossmatched_prior'
            elif len(matches)!=1:h='multiple_crossmatched_prior_rows'
            else:
                z=matches[0]
                if z['comp'] in UNKNOWN_COMP:h='unknown_prior_competition'
                elif z['year']!=row['season_start']-1:h='year_not_consecutive_candidate'
                elif z['comp']!=row['competition']:h='different_candidate_competition'
                elif len(rs)!=1 or z['team']!=rs[0]['team']:h='different_team'
                else:
                    h='same_team_competition_year_candidate'; trend.append(dict(uid=u,name=x['name'],competition=row['competition'],previous_rating=z['rating'],current_rating=row['league_rating'],previous_minutes=z['minutes'],current_minutes=row['league_minutes'],rating_delta=round(row['league_rating']-z['rating'],4)))
            history[h]+=1
    assert sum(counts.values())==len(q) and sum(history.values())==len(original)
    return dict(population=len(cur['players']),decoded_unique=len(q),undecoded_or_invalid=len(cur['players'])-len(q),exclusive_statuses=dict(counts),overlapping_flags=dict(flags),potential_recovery_by_fixture_evidence=dict(recovery),examples=dict(examples),historical_overlap=dict(history),trend_summary=dict(count=len(trend),up=sum(x['rating_delta']>.05 for x in trend),down=sum(x['rating_delta']<-.05 for x in trend),stable=sum(abs(x['rating_delta'])<=.05 for x in trend)),trend_examples=sorted(trend,key=lambda x:-x['rating_delta'])[:10]+sorted(trend,key=lambda x:x['rating_delta'])[:10],prior_history_enabled=False,write_authorized=False)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder',type=Path);a=p.parse_args();verify_motor()
    refs=[SAVES[0],SAVES[2]]; paths=[a.folder/r[0] for r in refs]
    for path,ref in zip(paths,refs):
        if not path.is_file() or sha(path)!=ref[1]:raise ValueError('Referencia incorrecta: '+path.name)
    old=read_save(paths[0],True);cur=read_save(paths[1],True)
    for state,ref in zip((old,cur),refs):
        if (state['sha'],state['game_date'],len(state['players']))!=(ref[1],ref[2],ref[3]):raise ValueError('Estado incompatible')
    data,_,report=prepare(old,cur); rows,w=archive_read(paths[1]); print('Auditando cobertura mundial e historial...',flush=True)
    result=audit(old,cur,rows,data)
    for path,ref in zip(paths,refs):
        if sha(path)!=ref[1]:raise ValueError('Guardado modificado durante lectura')
    out=Path(__file__).resolve().parent/('cobertura_mundial_'+dt.datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json')
    with out.open('x',encoding='utf-8') as f:json.dump(dict(schema=1,tool='WDP 0.9.57 coverage',extraction=report,audit=result,archive_warnings=w,write_authorized=False,native_save_identity_verified=False,season_closure_verified=False,limitations=['Potential recovery counts are not evaluated players.','Fixture candidates are not verified leagues or season closure.','Historical trends are descriptive only; no prior season start CA or verified historical peer score.','No automatic merging of transfers or duplicate rows.','No writes to game or mod.']),f,ensure_ascii=False,indent=2,allow_nan=False)
    print('Informe creado:',out,flush=True)
if __name__=='__main__':main()
