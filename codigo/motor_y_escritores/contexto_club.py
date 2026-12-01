"""WDP 0.9.65: experimental club-context sensitivity. Offline, no writes to game."""
import argparse, collections, datetime as dt, json, statistics, math
from pathlib import Path
from comparar import SAVES
from extraer_temporada import read_save, unique, sha, verify_motor, prepare, date
from contrastar_historial import archive_read
from ligas_jugables import catalog, read_catalog_metadata
from evaluar_jugables import scope_members, preview_rows
from recuperar_jugables import recovered, decisions
from auditar_avanzado import enrich
from inteligencia_historica import past_pool, observations
from motor_comparativo import role, valid
from motor_inteligencia import benchmark
from motor_equilibrio import stats


def club_key(entries):
    if len(entries)!=1:return None
    x=entries[0]; uid=x.get('club_uid')
    if type(uid) is not int or uid<=0 or x.get('slot')!=0:return None
    return uid


def contexts(old, old_teams, teams, members):
    """Starting squad CA proxy; no reputation, wage or expectation claims."""
    prior=collections.defaultdict(list); current=collections.defaultdict(list)
    for t,entries in old_teams.items():
        k=club_key(entries)
        if k is not None:prior[k].append(t)
    for t,entries in teams.items():
        k=club_key(entries)
        if k is not None:current[k].append(t)
    squads=collections.defaultdict(list)
    for p in unique(old['players']).values():squads[p['team']].append(p['ca'])
    by=collections.defaultdict(list); counts=collections.Counter(); result={}; mapping={}
    for t,cs in members.items():
        if len(cs)!=1:counts['ambiguous_competition']+=1;continue
        c=next(iter(cs)); k=club_key(teams.get(t,[]))
        if k is None or len(prior[k])!=1 or len(current[k])!=1:counts['unmatched_club']+=1;by[c].append((t,None));continue
        ot=prior[k][0]; ca=squads[ot]
        if len(ca)<16:counts['small_starting_squad']+=1;by[c].append((t,None));continue
        score=statistics.median(sorted(ca,reverse=True)[:16]);by[c].append((t,score));mapping[t]=ot
    for c,group in by.items():
        good=[(t,v) for t,v in group if v is not None]
        if len(good)<8 or len(good)<.8*len(group):counts['insufficient_league_clubs']+=len(good);continue
        for t,v in good:
            other=[a for u,a in good if u!=t]
            rank=(sum(a<v for a in other)+.5*sum(a==v for a in other))/len(other)
            result[t]=dict(competition=c,club_strength_proxy=v,relative_rank=rank,prior_team=mapping[t],league_clubs=len(good))
            counts['club_proxy_available']+=1
    return result,dict(counts)


def contextual_benchmark(x, group, ctx):
    """Compare only same division, role and similar relative starting squad rank.
    Exclude own team in both benchmarks to isolate squad context, not club effects.
    """
    t=x['team']; k=ctx.get(t)
    if k is None:return None
    other=[y for y in group if y['team']!=t and y['team'] in ctx and y['competition']==x['competition'] and role(y['position'])==role(x['position'])]
    similar=[y for y in other if abs(ctx[y['team']]['relative_rank']-k['relative_rank'])<=.25]
    if len({y['team'] for y in similar})<4:return None
    b=benchmark(x,other); e=benchmark(x,similar)
    if not b or not e:return None
    # Do not accept wider age/CA tolerances merely to get a club sample.
    if e['age_range']>b['age_range'] or e['ca_range']>b['ca_range']:return None
    if e['age_range']!=b['age_range'] or e['ca_range']!=b['ca_range']:return None
    return dict(control_expected=b['expected'],context_expected=e['expected'],control_residual=b['residual'],context_residual=e['residual'],shift=e['residual']-b['residual'],peer_count=e['peer_count'],effective_peers=e['effective_peers'],peer_clubs=len({y['team'] for y in similar if abs(y['age_start']-x['age_start'])<=e['age_range'] and abs(y['start_ca']-x['start_ca'])<=e['ca_range']}))


def sensitivity(x, base, evidence):
    """One PA point at most, never change sign, CA or create a new correction.
    Keep the proposal entirely experimental; not a new final rule.
    """
    d=base['delta_pa']; result=dict(base)
    if not evidence or evidence['peer_clubs']<4 or abs(evidence['shift'])<.08 or not d or x.get('major_injury') is not False:return result
    if x.get('start_pa')!=x['pa']:return result
    shift=evidence['shift']; step=1 if shift>0 else -1
    # Reinforce only if context still demonstrates an extreme; otherwise temper.
    if d>0 and step>0 and evidence['context_residual']<.18:return result
    if d<0 and step<0 and evidence['context_residual']>-.22:return result
    target=d+step
    if d>0:
        cap=1 if x['pa']>=190 else 3 if x['pa']>=180 else 8
        # Never truncate a previously exceptional proposal just due to a cap.
        target=min(max(d,cap),max(0,target))
    else:target=max(-6,min(0,target))
    target=max(max(x['ca'],base['new_ca'])-x['pa'],min(200-x['pa'],target))
    if target==d:return result
    return dict(result,delta_pa=target,new_pa=x['pa']+target,reasons=list(base['reasons'])+['sensibilidad experimental al contexto de plantilla inicial'],write_authorized=False)


def audit(rows, old, cur, ctx, obs):
    previous=unique(old['players']); now=unique(cur['players']); groups=collections.defaultdict(list); validrows={}; counts=collections.Counter()
    trial=[dict(x,prior_comparable=[dict(obs[x['uid']],verified=True)] if x['uid'] in obs else []) for x in rows]
    base,_=decisions(trial,True)
    for x in trial:
        u=x['uid']; p=now.get(u); q=previous.get(u)
        if not p or not q or p['birth']!=q['birth'] or not valid(x):continue
        k=ctx.get(p['team'])
        if k is None or k['competition']!=x['competition'] or q['team']!=k['prior_team']:continue
        if role(q['position'])!=role(x['position']):continue
        y=dict(x,team=p['team'],start_pa=q['pa']);validrows[u]=y;groups[y['competition'],role(y['position'])].append(y)
    out=[]; examples=[]; evidence_examples=[]; by=collections.defaultdict(collections.Counter)
    for b in base:
        u=b['uid'];x=validrows.get(u);c=str(b['competition']);e=None
        if x is None:s='context_unavailable_or_transfer'
        else:
            e=contextual_benchmark(x,groups[x['competition'],role(x['position'])],ctx)
            s='context_comparison_available' if e and e['peer_clubs']>=4 else 'insufficient_context_peers'
        counts[s]+=1;by[c][s]+=1
        y=sensitivity(x,b,e) if x is not None and s=='context_comparison_available' else b
        out.append(y)
        if s=='context_comparison_available':
            item=dict(uid=u,name=b['name'],competition=b['competition'],source=b['source'],rating=b['rating'],club_context=ctx[x['team']],evidence=e,control_pa=b['delta_pa'],experimental_pa=y['delta_pa'],write_authorized=False)
            evidence_examples.append(item)
            if y['delta_pa']!=b['delta_pa']:examples.append(item)
    return dict(evaluated=len(base),counts=dict(counts),by_competition={c:dict(v) for c,v in by.items()},control=stats(base),experimental=stats(out),changed=len(examples),increased=sum(x['experimental_pa']>x['control_pa'] for x in examples),decreased=sum(x['experimental_pa']<x['control_pa'] for x in examples),changed_examples=examples[:60],largest_context_shifts=sorted(evidence_examples,key=lambda x:-abs(x['evidence']['shift']))[:20],write_authorized=False)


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
    data,coverage=preview_rows(old,cur,members,diagnostics,original);archive,hw=archive_read(paths[1]);extra,ac=recovered(old,cur,archive,members,diagnostics,data['rows']);rows=enrich({'rows':data['rows']+extra},old,cur)['rows']
    old_archive,aw=archive_read(paths[0]);past,_=past_pool(old,cur,old_archive,archive);obs,_=observations(past,rows,old,cur)
    print('Contrastando contexto de plantilla inicial y rendimiento comparable...',flush=True)
    ctx,counts=contexts(old,old_teams,teams,members)
    result=dict(schema=1,tool='WDP 0.9.65 club context sensitivity',scope='male playable only, user declared, exact checkpoint',extraction=report,coverage=coverage,archive_candidates=ac,club_counts=counts,clubs=[dict(team=t,**v,club=teams[t][0]['name']) for t,v in sorted(ctx.items())],experiment=audit(rows,old,cur,ctx,obs),warnings=dict(metadata=w,old_metadata=ow,archive=hw,old_archive=aw),automatic_playable_detection=False,season_closure_verified=False,native_save_identity_verified=False,write_authorized=False,limitations=['Starting squad CA proxy (median of 16 highest CA at June 2027), not reputation or actual club expectations. Club membership at endpoints only; seasonal turnover not verified.','Ranks among current regular clubs with prior squad mapped; not necessarily same division at start.','Same division and role, similar squad rank; counterfactual only. No new PA correction from zero, at most one point change, no CA changes.','Historic CA proxy and archive attribution remain unverified; no medical or inactivity penalties.','No game or mod writes.'])
    for path,ref in zip(paths,refs):
        if sha(path)!=ref[1]:raise ValueError('Guardado modificado durante lectura')
    out=Path(__file__).resolve().parent/('contexto_club_'+dt.datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json')
    with out.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)
    print('Informe creado:',out,flush=True)
if __name__=='__main__':main()
