"""0.9.62: experimental two-season comparison. Never writes to FM or WDP."""
import argparse, collections, datetime as dt, json, statistics
from pathlib import Path
from comparar import SAVES
from extraer_temporada import read_save, unique, sha, verify_motor, prepare, date, age
from contrastar_historial import reader_index, signature, archive_read
from cobertura_mundial import active
from ligas_jugables import catalog, read_catalog_metadata
from evaluar_jugables import SCOPE, scope_members, preview_rows
from auditar_avanzado import enrich
from recuperar_jugables import recovered, decisions, same_sig
from motor_comparativo import role, valid
from motor_inteligencia import benchmark
from motor_equilibrio import stats


def grouped(rows, index, year=None):
    out=collections.defaultdict(list)
    for r in rows:
        uid=index.get(r['reader'])
        if uid is not None and (year is None or r.get('year')==year) and active(r):
            out[uid].append(r)
    return out


def past_pool(old, cur, old_archive, archive):
    """Prior 2026/27 rows corroborated across snapshots; end-season CA is a proxy only."""
    p,q=unique(old['players']),unique(cur['players']); ix,iy=reader_index(p),reader_index(q)
    live=grouped(old['league'],ix); archived=grouped(old_archive,ix,2026); later=grouped(archive,iy,2026)
    counts=collections.Counter(); result=[]; end=date(old['game_date'])
    for uid,x in p.items():
        if uid not in q or x['birth']!=q[uid]['birth'] or ix.get(x['reader'])!=uid or iy.get(q[uid]['reader'])!=uid or not x.get('position'):continue
        l,h,k=live[uid],archived[uid],later[uid]
        if len(k)!=1:
            counts['missing_or_ambiguous_later_archive']+=1;continue
        b=k[0];c=b.get('comp'); sig=signature(b)
        if c not in SCOPE or b['team']!=x['team'] or sig is None:
            counts['outside_scope_or_invalid_prior']+=1;continue
        # When both sources are positive require agreement, never merge.
        if len(l)>1 or len(h)>1 or not (l or h):
            counts['missing_or_ambiguous_earlier_source']+=1;continue
        if l and (l[0].get('slot')!=0 or l[0]['team']!=b['team'] or not same_sig(signature(l[0]),sig)):
            counts['active_prior_mismatch']+=1;continue
        if h and (h[0]['team']!=b['team'] or h[0]['comp']!=c or not same_sig(signature(h[0]),sig)):
            counts['archive_prior_mismatch']+=1;continue
        n=2*(SCOPE[c][1]-1)
        if b['rated']>n or b['minutes']>n*90:
            counts['invalid_sample']+=1;continue
        a=age(date(x['birth']),end)
        r=dict(uid=uid,team=x['team'],competition=c,position=x['position'],age=a,age_start=a,start_ca=x['ca'],ca=x['ca'],pa=x['pa'],league_matches=b['rated'],league_minutes=b['minutes'],fixture_count=n,league_rating=b['rating'],goals90=b['goals']*90/b['minutes'],assists90=b['assists']*90/b['minutes'],source='prior_active_crossmatch' if l else 'prior_archive_crossmatch',signature=sig)
        if not valid(r):counts['invalid_sample']+=1;continue
        counts[r['source']]+=1;result.append(r)
    return result,dict(counts)


def observations(past, current, old, cur):
    """Same club, competition and role; previous peers based on CA/age at season end."""
    by={r['uid']:r for r in past}; groups=collections.defaultdict(list); comps=collections.Counter()
    for r in past:
        groups[r['competition'],role(r['position'])].append(r);comps[r['competition']]+=1
    p,q=unique(old['players']),unique(cur['players']);out={};counts=collections.Counter()
    for x in current:
        u=x['uid']; r=by.get(u)
        if r is None:counts['no_corroborated_prior']+=1;continue
        if u not in p or u not in q or r['competition']!=x['competition'] or p[u]['team']!=q[u]['team'] or role(r['position'])!=role(x['position']):
            counts['changed_context']+=1;continue
        if x.get('season')!=2028 or x.get('season_start')!=2027 or r['league_minutes']<1800 or r['league_matches']<20:
            counts['insufficient_prior_exposure_or_year']+=1;continue
        # Reject identical prior/current aggregate as a possible repeated row.
        m=x['league_minutes']; current_sig=(m,x['league_matches'],round(x['goals90']*m/90),round(x['assists90']*m/90),x['league_rating'])
        if same_sig(r['signature'],current_sig):counts['identical_season_signature']+=1;continue
        c=r['competition']; b=benchmark(r,groups[c,role(r['position'])]) if comps[c]>=40 else None
        if b is None:counts['insufficient_prior_peers']+=1;continue
        # Use the basic score for historical records; no fabricated advanced fields.
        out[u]=dict(season=2027,percentile=b['performance_percentile'],residual=b['residual'],minutes=r['league_minutes'],rating=r['league_rating'],matches=r['league_matches'],peer_count=b['peer_count'],effective_peers=b['effective_peers'],source=r['source'],verified=False,ca_proxy='end_of_prior_season',write_authorized=False)
        counts['historical_comparison_available']+=1
    return out,dict(counts)


def simulate(rows, obs):
    """Internal counterfactual flag feeds existing engine; it is NOT live verification."""
    control,_=decisions(rows,True)
    # Existing engine expects a verified flag. It is enabled ONLY in this in-memory hypothetical branch.
    trial=[dict(x,prior_comparable=[dict(obs[x['uid']],verified=True)] if x['uid'] in obs else []) for x in rows]
    result,_=decisions(trial,True)
    a={r['uid']:r for r in control};b={r['uid']:r for r in result}
    if a.keys()!=b.keys():raise ValueError('Historical experiment changed evaluation population')
    changed=[]
    for uid,y in b.items():
        x=a[uid]
        if (x['delta_pa'],x['delta_ca'])!=(y['delta_pa'],y['delta_ca']):
            if uid not in obs:raise ValueError('Unexpected change without history')
            changed.append(dict(uid=uid,name=y['name'],competition=y['competition'],source=y['source'],prior=obs[uid],current_rating=y['rating'],current_residual=y['residual'],control_pa=x['delta_pa'],historical_pa=y['delta_pa'],control_ca=x['delta_ca'],historical_ca=y['delta_ca'],reasons=y['reasons'],write_authorized=False))
    subset=[u for u in a if u in obs]
    changed.sort(key=lambda x:(-abs(x['historical_pa']-x['control_pa']),x['uid']))
    return dict(evaluated=len(a),historical_eligible_evaluated=len(subset),control=stats(control),historical=stats(result),historical_subset_control=stats([a[u] for u in subset]),historical_subset_trial=stats([b[u] for u in subset]),changed=len(changed),pa_increased_vs_control=sum(x['historical_pa']>x['control_pa'] for x in changed),pa_decreased_vs_control=sum(x['historical_pa']<x['control_pa'] for x in changed),examples=changed[:40],write_authorized=False)


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('folder',type=Path);args=parser.parse_args();verify_motor()
    refs=[SAVES[0],SAVES[2]];paths=[args.folder/r[0] for r in refs]
    for path,ref in zip(paths,refs):
        if not path.is_file() or sha(path)!=ref[1]:raise ValueError('Referencia incorrecta: '+path.name)
    old=read_save(paths[0],True);cur=read_save(paths[1],True)
    for state,ref in zip((old,cur),refs):
        if (state['sha'],state['game_date'],len(state['players']))!=(ref[1],ref[2],ref[3]):raise ValueError('Estado incompatible')
    original,_,report=prepare(old,cur);tables,teams,comps,w=read_catalog_metadata(paths[1]);start,end=map(date,(old['game_date'],cur['game_date']))
    inventory=catalog(cur,tables,teams,comps,original,start,end);members,diagnostics=scope_members(cur,inventory,start,end)
    data,coverage=preview_rows(old,cur,members,diagnostics,original);archive,hw=archive_read(paths[1]);extra,counts=recovered(old,cur,archive,members,diagnostics,data['rows'])
    rows=enrich({'rows':data['rows']+extra},old,cur)['rows']
    print('Contrastando historial de 2026/27 y calculando comparaciones experimentales...',flush=True)
    old_archive,ow=archive_read(paths[0]);past,pc=past_pool(old,cur,old_archive,archive);obs,oc=observations(past,rows,old,cur)
    result=dict(schema=1,tool='WDP 0.9.62 historical counterfactual',scope='male playable only, user declared, exact checkpoint',extraction=report,coverage=coverage,archive_candidates=counts,prior_pool=len(past),prior_pool_counts=pc,prior_pool_by_competition=dict(collections.Counter(str(x['competition']) for x in past)),history_counts=oc,history_by_competition=dict(collections.Counter(str(x['competition']) for x in rows if x['uid'] in obs)),experiment=simulate(rows,obs),warnings=dict(metadata=w,archive=hw,old_archive=ow),historical_year_verified=False,historical_ca_start_verified=False,automatic_playable_detection=False,season_closure_verified=False,native_save_identity_verified=False,write_authorized=False,limitations=['2027 archive year corroborated in screenshots for Tapsoba and Doumbia only.','Prior-season CA and age use end-of-season snapshot as proxy; not true starting CA.','Prior source match is experimental; hypothetical engine flag not actual verification.','Only same club, competition and role; no merging, medical or inactivity penalties.','No game or mod writes.'])
    for path,ref in zip(paths,refs):
        if sha(path)!=ref[1]:raise ValueError('Guardado modificado durante lectura')
    out=Path(__file__).resolve().parent/('inteligencia_historica_'+dt.datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json')
    with out.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)
    print('Informe creado:',out,flush=True)
if __name__=='__main__':main()
