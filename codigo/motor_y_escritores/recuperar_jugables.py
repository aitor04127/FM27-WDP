"""WDP 0.9.61: counterfactual archived rows and same-tier fallback. No game writes."""
import argparse, collections, datetime as dt, json, statistics
from pathlib import Path
from comparar import SAVES
from extraer_temporada import read_save, unique, sha, verify_motor, prepare, date, age
from contrastar_historial import reader_index, signature, archive_read
from cobertura_mundial import active
from ligas_jugables import catalog, read_catalog_metadata
from evaluar_jugables import scope_members, preview_rows
from auditar_avanzado import enrich
from motor_comparativo import valid, role
from motor_inteligencia import benchmark
from motor_avanzado import enhanced, evaluate, METRICS
from motor_equilibrio import stats
from calibrar import bounded

ARCHIVE_COMPS={11,16}
TIER={6026:3,6027:3,**{6400+i:4 for i in range(5)}}

def same_sig(a,b):
    return a is not None and b is not None and a[:4]==b[:4] and abs(a[4]-b[4])<=.005000001

def recovered(old,cur,history,members,diagnostics,base):
    p,q=unique(old['players']),unique(cur['players']); ix,iy=reader_index(p),reader_index(q)
    previous=collections.defaultdict(list); hist=collections.defaultdict(list); act=set()
    for r in old['league']:
        u=ix.get(r['reader'])
        if u is not None and signature(r) is not None:previous[u].append(signature(r))
    for r in cur['league']:
        u=iy.get(r['reader'])
        if u is not None and active(r):act.add(u)
    for r in history:
        u=iy.get(r['reader'])
        if u is not None:hist[u].append(r)
    start,end=map(date,(old['game_date'],cur['game_date']))
    injured={i['reader'] for i in cur['injuries'] if i['reader'] is not None and (i['date'] is None or start<=date(i['date'])<=end) and i['severity'] in ('MAJOR','UNKNOWN',None)}
    seen={r['uid'] for r in base}; out=[]; counts=collections.defaultdict(collections.Counter)
    for u,x in q.items():
        opts=members.get(x['team'],set())
        if len(opts)!=1:continue
        c=next(iter(opts))
        if c not in ARCHIVE_COMPS:continue
        count=counts[str(c)];count['roster']+=1
        if u in seen or u in act:count['active_or_existing']+=1;continue
        if iy.get(x['reader'])!=u or u not in p or p[u]['birth']!=x['birth'] or ix.get(p[u]['reader'])!=u or not x.get('position'):
            count['missing_identity_or_position']+=1;continue
        # Any other positive record for the same year, even below sample threshold,
        # makes attribution ambiguous. Never merge transfers or duplicate rows.
        rs=[r for r in hist[u] if r.get('year')==2027 and active(r)]
        if len(rs)!=1:count['ambiguous_archive' if rs else 'no_archive']+=1;continue
        r=rs[0];sig=signature(r); n=2*(diagnostics[c]['expected_teams']-1)
        if r['team']!=x['team'] or r['comp']!=c:count['wrong_team_or_comp']+=1;continue
        if sig is None or r['rated']>n or r['minutes']>n*90:count['invalid_sample']+=1;continue
        if any(same_sig(sig,s) for s in previous[u]):count['prior_snapshot_match']+=1;continue
        b=date(x['birth']); prior=p[u]
        row=dict(uid=u,name=x['name'],birth=x['birth'],ca=x['ca'],pa=x['pa'],start_ca=prior['ca'],age=age(b,end),age_start=age(b,start),position=x['position'],season=end.year,competition=c,season_start=2027,fixture_count=n,league_rating=r['rating'],league_matches=r['rated'],league_minutes=r['minutes'],goals90=r['goals']*90/r['minutes'],assists90=r['assists']*90/r['minutes'],advanced={},major_injury=x['reader'] in injured,prior_comparable=[],competition_confirmed=False,season_closed=False,identity_verified=False,write_authorized=False,source='archive_unverified')
        if not valid(row) or not 14<=row['age_start']<=65:count['invalid_engine_input']+=1;continue
        out.append(row);count['candidate']+=1
    return out,{k:dict(v) for k,v in counts.items()}

def decisions(rows,allow_fallback=False):
    if len({r['uid'] for r in rows})!=len(rows):raise ValueError('duplicate uid')
    eligible=[dict(r,advanced_verified=r.get('source')!='archive_unverified') for r in rows if valid(r) and 14<=r['age_start']<=65]
    local=collections.defaultdict(list); comps=collections.defaultdict(list); tiers=collections.defaultdict(list)
    for r in eligible:
        c=r['competition'];pos=role(r['position']);local[c,pos].append(r);comps[c].append(r)
        if c in TIER:tiers[TIER[c],pos].append(r)
    result=[]; held=collections.Counter()
    for x in eligible:
        c=x['competition'];pos=role(x['position']);g=local[c,pos]; b=benchmark(x,g) if len(comps[c])>=40 else None; mode='local'
        if b is None and allow_fallback and c in TIER and len(comps[c])>=40:
            g=tiers[TIER[c],pos];b=benchmark(x,g);mode='same_tier_fallback'
        if b is None:held[str(c)]+=1;continue
        e=enhanced(x,g,b);e['performance_percentile']=bounded(b['performance_percentile'],e['advanced_percentiles'],METRICS.get(pos,{}))
        strength=statistics.median(p['start_ca'] for p in comps[c] if p['uid']!=x['uid'])
        result.append(dict(uid=x['uid'],name=x.get('name'),competition=c,source=x.get('source','active'),peer_mode=mode,peer_count=b['peer_count'],effective_peers=b['effective_peers'],rating=x['league_rating'],residual=b['residual'],**evaluate(x,e,strength)))
    return result,dict(held)

def experiment(base,extra):
    baseline,_=decisions(base); with_archive,_=decisions(base+extra); combined,held=decisions(base+extra,True)
    b={r['uid']:r for r in baseline}; a={r['uid']:r for r in with_archive}; z={r['uid']:r for r in combined}
    new_archive=[r for r in combined if r['source']=='archive_unverified']; fallback=[r for r in combined if r['peer_mode']=='same_tier_fallback'];
    def summary(rs):return dict(evaluated=len(rs),metrics=stats(rs),by_competition=dict(collections.Counter(str(r['competition']) for r in rs)))
    def examples(rs):return sorted(rs,key=lambda r:(-abs(r['delta_pa']),r['uid']))[:16]
    return dict(control=summary(baseline),archive_only=summary(with_archive),combined=summary(combined),archive_evaluated=summary(new_archive),fallback_evaluated=summary(fallback),held=held,common_decisions_changed=sum(any(b[u][k]!=z[u][k] for k in ('delta_pa','delta_ca')) for u in b.keys()&z.keys()),fallback_changed_existing=sum(any(a[u][k]!=z[u][k] for k in ('delta_pa','delta_ca')) for u in a.keys()&z.keys()),archive_examples=examples(new_archive),fallback_examples=examples(fallback),write_authorized=False)

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('folder',type=Path);args=parser.parse_args();verify_motor()
    refs=[SAVES[0],SAVES[2]]; paths=[args.folder/r[0] for r in refs]
    for path,ref in zip(paths,refs):
        if not path.is_file() or sha(path)!=ref[1]:raise ValueError('Referencia incorrecta: '+path.name)
    old=read_save(paths[0],True);cur=read_save(paths[1],True)
    for state,ref in zip((old,cur),refs):
        if (state['sha'],state['game_date'],len(state['players']))!=(ref[1],ref[2],ref[3]):raise ValueError('Estado incompatible')
    original,_,report=prepare(old,cur);tables,teams,comps,w=read_catalog_metadata(paths[1]);start,end=map(date,(old['game_date'],cur['game_date']))
    inventory=catalog(cur,tables,teams,comps,original,start,end);members,diagnostics=scope_members(cur,inventory,start,end)
    data,coverage=preview_rows(old,cur,members,diagnostics,original); history,hw=archive_read(paths[1]);extra,counts=recovered(old,cur,history,members,diagnostics,data['rows'])
    base=enrich(data,old,cur)['rows'];extra=enrich({'rows':extra},old,cur)['rows']
    print('Evaluando control, archivo experimental y comparacion entre grupos del mismo nivel...',flush=True)
    result=dict(schema=1,tool='WDP 0.9.61 archive and tier preview',extraction=report,scope='male playable only, user declared, exact checkpoint',coverage=coverage,archive_candidates=counts,experiment=experiment(base,extra),warnings=dict(metadata=w,archive=hw),historical_year_verified=False,automatic_playable_detection=False,season_closure_verified=False,native_save_identity_verified=False,write_authorized=False,limitations=['Archived year and competition unverified; counterfactual only.','No advanced stats from archived rows; active advanced weights experimental.','Only same Spanish tier and role fallback; existing local comparisons preserved.','No transfer merging, youth or inactivity evaluation, advanced medical or historical penalties.','No game or mod writes.'])
    for path,ref in zip(paths,refs):
        if sha(path)!=ref[1]:raise ValueError('Guardado modificado durante lectura')
    out=Path(__file__).resolve().parent/('recuperacion_jugable_'+dt.datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json')
    with out.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)
    print('Informe creado:',out,flush=True)
if __name__=='__main__':main()
