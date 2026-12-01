"""WDP 0.9.60: audit archived season rows and comparison coverage, male playable scope only."""
import argparse, collections, datetime as dt, json
from pathlib import Path
from comparar import SAVES
from extraer_temporada import read_save, unique, sha, verify_motor, prepare, date
from contrastar_historial import reader_index, signature, archive_read
from cobertura_mundial import active
from ligas_jugables import catalog, read_catalog_metadata
from evaluar_jugables import scope_members, preview_rows
from motor_comparativo import valid, role
from motor_inteligencia import benchmark


def peer_audit(rows):
    groups=collections.defaultdict(list); comps=collections.defaultdict(list)
    eligible=[r for r in rows if valid(r) and 14<=r['age_start']<=65]
    for r in eligible:
        groups[r['competition'],role(r['position'])].append(r); comps[r['competition']].append(r)
    ids={r['uid'] for r in eligible}; counts=collections.Counter(); by=collections.defaultdict(collections.Counter)
    for r in rows:
        c=r['competition']
        if r['uid'] not in ids: status='invalid_engine_input'
        elif len(comps[c])<40: status='small_competition_sample'
        elif benchmark(r,groups[c,role(r['position'])]) is None: status='insufficient_age_role_ca_peers'
        else: status='evaluated'
        counts[status]+=1; by[str(c)][status]+=1
    return dict(counts=dict(counts),by_competition={k:dict(v) for k,v in by.items()})


def archive_audit(old,cur,archive,members):
    p,q=unique(old['players']),unique(cur['players']); ix,iy=reader_index(p),reader_index(q)
    previous=collections.defaultdict(list); current=collections.defaultdict(list); historical=collections.defaultdict(list)
    for r in old['league']:
        u=ix.get(r['reader'])
        if u in q and q[u]['birth']==p[u]['birth'] and signature(r) is not None: previous[u,r['team']].append(signature(r))
    for r in cur['league']:
        u=iy.get(r['reader'])
        if u is not None: current[u].append(r)
    for r in archive:
        u=iy.get(r['reader'])
        if u is not None: historical[u].append(r)
    per=collections.defaultdict(collections.Counter); examples=collections.defaultdict(list); refs=collections.defaultdict(collections.Counter)
    for u,x in q.items():
        opts=members.get(x['team'],set())
        if len(opts)!=1: continue
        c=next(iter(opts)); key=str(c); counts=per[key]; counts['roster']+=1
        rs=current[u]
        if any(active(r) for r in rs): counts['active_league_row']+=1; continue
        counts['no_active_league_row']+=1
        a=cur['activity'].get(x['reader'],cur['activity'].get(str(x['reader']),[]))
        if any(active({'apps':z[0],'minutes':z[1]}) for z in a):counts['other_positive_activity']+=1
        candidates=[]; unknown=[]; other=[]
        for r in historical[u]:
            sig=signature(r)
            if sig is None or r['team']!=x['team']:continue
            if any(s[:4]==sig[:4] and abs(s[4]-sig[4])<=.005000001 for s in previous[u,x['team']]):
                counts['prior_snapshot_matching_rows']+=1;continue
            refs[key][f"{r['year']}:{r['comp']}"]+=1
            if r['year']!=2027:continue
            if r['comp']==c:candidates.append(r)
            elif r['comp'] in (None,65535,-1):unknown.append(r)
            else:other.append(r)
        if len(candidates)==1 and not unknown and not other: status='unique_year_and_comp_candidate'
        elif candidates or unknown or other:status='ambiguous_or_unmapped_year_candidate'
        else:status='no_2027_archive_candidate'
        counts[status]+=1
        if len(examples[key])<12 and (candidates or unknown or other):
            examples[key].append(dict(uid=u,name=x['name'],team=x['team'],status=status,rows=[{k:r[k] for k in ('year','comp','team','minutes','rated','goals','assists','rating')} for r in (candidates+unknown+other)[:4]],write_authorized=False))
    return dict(by_competition={k:dict(v) for k,v in per.items()},archive_year_comp_rows={k:dict(v) for k,v in refs.items()},examples=dict(examples),historical_year_verified=False,write_authorized=False)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder',type=Path);a=p.parse_args();verify_motor()
    refs=[SAVES[0],SAVES[2]]; paths=[a.folder/r[0] for r in refs]
    for path,ref in zip(paths,refs):
        if not path.is_file() or sha(path)!=ref[1]:raise ValueError('Referencia incorrecta: '+path.name)
    old=read_save(paths[0],True);cur=read_save(paths[1],True)
    for state,ref in zip((old,cur),refs):
        if (state['sha'],state['game_date'],len(state['players']))!=(ref[1],ref[2],ref[3]):raise ValueError('Estado incompatible')
    original,_,report=prepare(old,cur); tables,teams,comps,w=read_catalog_metadata(paths[1]);start,end=map(date,(old['game_date'],cur['game_date']))
    inventory=catalog(cur,tables,teams,comps,original,start,end); members,diagnostics=scope_members(cur,inventory,start,end)
    data,coverage=preview_rows(old,cur,members,diagnostics,original)
    print('Contrastando registros archivados y cobertura de comparaciones...',flush=True)
    history,hw=archive_read(paths[1]); audit=archive_audit(old,cur,history,members); peers=peer_audit(data['rows'])
    for path,ref in zip(paths,refs):
        if sha(path)!=ref[1]:raise ValueError('Guardado modificado durante lectura')
    result=dict(schema=1,tool='WDP 0.9.60 archive and peer audit',extraction=report,scope='male playable only, user declared, exact checkpoint',competitions=diagnostics,coverage=coverage,archive=audit,peer_coverage=peers,warnings=dict(metadata=w,archive=hw),write_authorized=False,season_closure_verified=False,native_save_identity_verified=False,limitations=['Archived year and competition references are candidates, not verified season attribution.','No archive row is used in proposals.','No female or view-only competitions included in the audited roster.','No automated scope detection; no game writes.'])
    out=Path(__file__).resolve().parent/('diagnostico_archivos_'+dt.datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json')
    with out.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)
    print('Informe creado:',out,flush=True)

if __name__=='__main__':main()
