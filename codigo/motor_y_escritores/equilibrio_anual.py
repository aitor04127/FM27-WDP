"""WDP 0.9.67: read-only annual guard and monitoring; no long-term simulation required."""
from collections import defaultdict
from motor_equilibrio import stats

EXCEPTION='excepcion por irrupcion extraordinaria confirmada'

def guard(row, proposal):
    """Keep CA diagnostics, but produce a conservative PA-only candidate for future integration.
    No result authorizes writing. Exceptional ceiling requires independently verified evidence.
    """
    ca,pa=row['ca'],row['pa']
    if not all(type(v) is int for v in (ca,pa,proposal['delta_pa'],proposal['delta_ca'],proposal['new_pa'],proposal['new_ca'])) or not 1<=ca<=pa<=200:
        raise ValueError('invalid ability values')
    if proposal['uid']!=row['uid'] or proposal['competition']!=row['competition']:
        raise ValueError('proposal identity mismatch')
    if pa+proposal['delta_pa']!=proposal['new_pa'] or ca+proposal['delta_ca']!=proposal['new_ca'] or not 1<=proposal['new_ca']<=proposal['new_pa']<=200 or proposal['new_pa']<ca:
        raise ValueError('inconsistent proposal')
    exceptional=EXCEPTION in proposal.get('reasons',[]) and all(row.get(k) is True for k in ('identity_verified','season_closed','competition_confirmed'))
    cap=1 if pa>=190 else 3 if pa>=180 else 12 if exceptional else 8
    delta=max(-6,ca-pa,min(cap,200-pa,proposal['delta_pa']))
    return dict(uid=row['uid'],competition=row['competition'],age_start=row['age_start'],pa_before=pa,ca_before=ca,new_pa=pa+delta,new_ca=ca,delta_pa=delta,delta_ca=0,diagnostic_delta_ca=proposal['delta_ca'],original_delta_pa=proposal['delta_pa'],capped=delta!=proposal['delta_pa'],source=row.get('source','active'),reasons=list(proposal.get('reasons',[]))+(['limite prudente anual de PA'] if delta!=proposal['delta_pa'] else []),write_authorized=False)

def distribution(rows):
    """Monitor only. No balancing quotas or changes to individuals."""
    n=len(rows); d=stats(rows)['delta_pa']; bands={}
    for threshold in (150,160,170,180,190):
        a=sum(r['pa_before']>=threshold for r in rows); b=sum(r['new_pa']>=threshold for r in rows)
        bands[str(threshold)]=dict(before=a,after=b,change=b-a,share_change_pp=round(100*(b-a)/n,5) if n else None)
    alerts=[]
    if n>=40:
        if abs(d['mean'])>.25:alerts.append('mean_pa_shift_over_0_25_review')
        if abs(bands['180']['share_change_pp'])>1:alerts.append('elite_180_share_shift_over_1pp_review')
        if abs(bands['190']['share_change_pp'])>1:alerts.append('elite_190_share_shift_over_1pp_review')
    return dict(evaluated=n,delta_pa=d,bands=bands,alerts=alerts)

def annual_preview(rows, proposals, scope):
    by={r['uid']:r for r in rows}; ids={p['uid'] for p in proposals}
    if len(by)!=len(rows) or len(ids)!=len(proposals):raise ValueError('duplicate uid')
    if ids-by.keys():raise ValueError('missing player')
    out=[]; comps=defaultdict(list); ages=defaultdict(list)
    for p in proposals:
        r=by[p['uid']]
        if r['competition'] not in scope:raise ValueError('outside declared male playable scope')
        g=guard(r,p);out.append(g);comps[g['competition']].append(g)
        a=g['age_start']; bucket=next(label for upper,label in ((18,'14-18'),(23,'19-23'),(28,'24-28'),(33,'29-33'),(100,'34+')) if a<=upper)
        ages[bucket].append(g)
    return dict(summary=distribution(out),by_competition={str(c):distribution(g) for c,g in sorted(comps.items())},by_age={c:distribution(g) for c,g in ages.items()},capped=sum(r['capped'] for r in out),rows=out,write_authorized=False,long_term_validated=False)
