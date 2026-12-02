"""Read-only official-club PA preview. Separate from legacy league cohorts and writer.
The frozen sporting formulas receive an internal projection of official counters;
no fixture count is fabricated. Only a diagnostic candidate can enter this route.
"""
from collections import Counter, defaultdict
import statistics
from motor_comparativo import role
from motor_inteligencia import benchmark
from motor_avanzado import enhanced, evaluate
from equilibrio_anual import guard, distribution

KINDS=('league','cup','continental')
FIELDS=('starts','substitute_appearances','minutes','rated_appearances','goals','assists','rating_tenths')
MODE='OFFICIAL_CLUB_CANDIDATE_V1'
FLAGS=dict(write_authorized=False,game_writes=0,period_verified=False,division_verified=False,native_save_identity_verified=False,season_closure_verified=False)

def integer(v,lo,hi):
    return type(v) is int and lo<=v<=hi

def check_counts(t):
    if not isinstance(t,dict) or set(t)!=set(FIELDS) or any(type(t[k]) is not int or t[k]<0 for k in FIELDS):raise ValueError('INVALID_OFFICIAL_COUNTERS')
    n=t['rated_appearances']; a=t['starts']+t['substitute_appearances']
    if n>a or not 10*n<=t['rating_tenths']<=100*n or (a==0 and any(t.values())):raise ValueError('INVALID_OFFICIAL_COUNTERS')
    return t

def project(row):
    """Strict adapter. Legacy field names are private formula inputs, never exported."""
    if row.get('statistics_mode')!=MODE or row.get('write_authorized') is not False:raise ValueError('INVALID_OFFICIAL_CONTRACT')
    if any(k in row for k in ('league_matches','league_minutes','league_rating','fixture_count','prior_comparable','medical','advanced')):raise ValueError('MIXED_STATISTICAL_CONTRACT')
    if not integer(row.get('uid'),1,2**63-1) or not integer(row.get('competition'),0,2**32-1) or row['competition'] in (65535,4294967295):raise ValueError('INVALID_IDENTITY')
    if not (integer(row.get('ca'),1,200) and integer(row.get('pa'),row['ca'],200) and integer(row.get('start_ca'),1,200) and integer(row.get('start_pa'),row['start_ca'],200)):raise ValueError('INVALID_ABILITIES')
    if not (integer(row.get('age_start'),14,65) and integer(row.get('age'),row['age_start'],65) and row['age']-row['age_start']<=2 and isinstance(row.get('position'),str) and row['position']):raise ValueError('INVALID_AGE_OR_POSITION')
    parts=row.get('by_kind')
    if not isinstance(parts,dict) or set(parts)!=set(KINDS):raise ValueError('INVALID_OFFICIAL_BUCKETS')
    for t in parts.values():check_counts(t)
    t=check_counts(row.get('combined'))
    if any(t[k]!=sum(p[k] for p in parts.values()) for k in FIELDS):raise ValueError('OFFICIAL_TOTAL_MISMATCH')
    apps=t['starts']+t['substitute_appearances']; n=t['rated_appearances']; m=t['minutes']; rating=t['rating_tenths']/(10*n) if n else None
    if n<15 or m<900:raise ValueError('INSUFFICIENT_OFFICIAL_SAMPLE')
    if not integer(row.get('season'),1900,3000):raise ValueError('INVALID_SEASON')
    # Unknown medical coverage and historic/advanced metrics are not promoted to verified evidence.
    # Preserve the frozen formula's absolute participation calibration (30 rated/2400 min).
    return dict(uid=row['uid'],competition=row['competition'],position=row['position'],age=row['age'],age_start=row['age_start'],season=row['season'],ca=row['ca'],pa=row['pa'],start_ca=row['start_ca'],start_pa=row['start_pa'],baseline_pa_verified=True,league_matches=n,league_minutes=m,league_rating=rating,goals90=t['goals']*90/m,assists90=t['assists']*90/m,advanced={},advanced_verified=False,major_injury=False,prior_comparable=[],competition_confirmed=False,season_closed=False,identity_verified=False,write_authorized=False,source='official_club_candidate')

def preview(rows, *, detail=False):
    """Diagnostic-only, same-division/role/age/CA peers; no mixed-scope fallback."""
    ids=[r.get('uid') for r in rows]
    if any(not integer(u,1,2**63-1) for u in ids) or len(set(ids))!=len(ids):raise ValueError('DUPLICATE_OR_INVALID_UID')
    cohorts=defaultdict(list); comps=defaultdict(list); projected={}; held=Counter(); out=[]
    reasons = {}
    def hold(uid, reason):
        held[reason] += 1
        if detail:
            reasons[uid] = reason
    for r in rows:
        try:p=project(r)
        except (ValueError,TypeError,KeyError) as e:
            hold(r['uid'], str(e) if isinstance(e,ValueError) else 'INVALID_ROW');continue
        projected[r['uid']]=p;cohorts[p['competition'],role(p['position'])].append(p);comps[p['competition']].append(p)
    for r in rows:
        p=projected.get(r['uid'])
        if p is None:continue
        c=p['competition'];group=cohorts[c,role(p['position'])]
        if len(comps[c])<40:hold(r['uid'], 'INSUFFICIENT_DIVISION_PEERS');continue
        b=benchmark(p,group)
        if b is None:hold(r['uid'], 'INSUFFICIENT_COMPARABLE_PEERS');continue
        e=enhanced(p,group,b);strength=statistics.median(x['start_ca'] for x in comps[c] if x['uid']!=p['uid'])
        prop=evaluate(p,e,strength)
        # Never suggest a reduction based on unverified medical/temporal evidence.
        if prop['delta_pa']<0:
            prop=dict(prop,delta_pa=0,new_pa=p['pa'],new_ca=min(prop['new_ca'],p['pa']),delta_ca=min(prop['new_ca'],p['pa'])-p['ca'],reasons=prop['reasons']+['reduccion retenida: evidencia anual/medica no verificada'])
        g=guard(p,dict(prop,uid=p['uid'],competition=c))
        out.append(dict(g,status='OFFICIAL_PA_PREVIEW_ONLY',statistics_mode=MODE,official_appearances=r['combined']['starts']+r['combined']['substitute_appearances'],official_rated_appearances=p['league_matches'],official_minutes=p['league_minutes'],official_rating=p['league_rating'],official_goals=r['combined']['goals'],official_assists=r['combined']['assists'],peer_count=b['peer_count'],residual=b['residual'],**{k:v for k,v in FLAGS.items() if k!='write_authorized'}))
    assert len(out)+sum(held.values())==len(rows)
    return dict(status='OFFICIAL_MOTOR_DIAGNOSTIC_ONLY',statistics_mode=MODE,examined=len(rows),eligible=len(projected),evaluated=len(out),held=dict(held),summary=distribution(out),rows=out,**FLAGS,**(dict(held_by_uid=reasons) if detail else {}))
