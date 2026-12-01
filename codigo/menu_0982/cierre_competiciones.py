"""Conservative round-robin evidence, never authority to write FM memory."""
import argparse,collections,datetime as dt,json
from pathlib import Path
from extraer_temporada import BUILD,verify_motor

def validint(x):return type(x) is int and x>=0

def score(x):return validint(x) and x<=100

def inspect_table(t):
 rows=t['rows']; n=t['count']; teams={r['team'] for r in rows}
 if not validint(n) or not 6<=n<=30 or len(rows)!=n or len(teams)!=n or not all(validint(u) for u in teams):return None,'UNSUPPORTED_TABLE_SHAPE'
 if any(r['rounds']!=n-1 or len(r['matches'])!=2*(n-1) for r in rows):return None,'UNSUPPORTED_TABLE_SHAPE'
 if any(r['played']!=2*(n-1) for r in rows):return None,'TABLE_INCOMPLETE'
 pairs={}; away={}
 for r in rows:
  u=r['team']; expected={(s,v) for v in teams-{u} for s in ('home','away')}; seen=set(); totals=[0]*5
  for m in r['matches']:
   k=m['side'],m['opponent']; a,b=m['gf'],m['ga']
   if k not in expected or k in seen or not score(a) or not score(b):return None,'TABLE_SLOT_INVALID'
   seen.add(k); totals[0]+=int(a>b);totals[1]+=int(a==b);totals[2]+=int(a<b);totals[3]+=a;totals[4]+=b
   if k[0]=='home':pairs[u,k[1]]=(a,b)
   else:away[k[1],u]=(b,a)
  if seen!=expected or totals!=[r[k] for k in ('won','drawn','lost','gf','ga')]:return None,'TABLE_TOTAL_MISMATCH'
 if pairs!=away:return None,'TABLE_RECIPROCAL_MISMATCH'
 return pairs,'TABLE_COMPLETE'

def review(raw):
 if raw['schema']!=1 or raw['build']!=BUILD:raise ValueError('Unsupported source')
 today=dt.date.fromisoformat(raw['date']);groups=collections.defaultdict(list); unknown=0
 for f in raw['fixtures']:
  if not validint(f['comp']) or not validint(f['season']):unknown+=1;continue
  groups[f['comp'],f['season']].append(f)
 bycomp=collections.defaultdict(list)
 for t in raw['tables']:
  if validint(t['comp']):bycomp[t['comp']].append(t)
 st=collections.defaultdict(list)
 for s in raw['stages']:st[s['id']].append(s)
 out=[]
 for (comp,season),fs in sorted(groups.items()):
  row=dict(competition=comp,season_start=season,observed=len(fs),season_closure_verified=False,write_authorized=False)
  dates=[]
  try:
   dates=[dt.date.fromisoformat(f['date']) for f in fs]
  except (TypeError,ValueError):pass
  if len(dates)!=len(fs):status='INVALID_DATE'
  elif any(f['played'] is not True for f in fs) or max(dates)>today:status='PENDING_FIXTURES'
  elif (today-max(dates)).days<7:status='WAITING_SETTLEMENT'
  elif len(bycomp[comp])!=1:status='TABLE_MISSING_OR_AMBIGUOUS'
  else:
   pairs,status=inspect_table(bycomp[comp][0])
   if pairs is not None:
    ids={f['stage'] for f in fs}
    if len(ids)!=1 or None in ids:status='MULTIPLE_OR_UNKNOWN_STAGES'
    elif len(st[next(iter(ids))])!=1 or st[next(iter(ids))][0]['comp']!=comp or st[next(iter(ids))][0]['round'] is not None:status='STAGE_NOT_LEAGUE_SHAPED'
    else:
     fixture_pairs={(f['home'],f['away']):(f['hg'],f['ag']) for f in fs}
     if len(fixture_pairs)!=len(fs) or fixture_pairs.keys()!=pairs.keys():status='FIXTURE_COVERAGE_MISMATCH'
     elif any(not score(a) or not score(b) for a,b in fixture_pairs.values()):status='FIXTURE_SCORE_MISSING'
     elif fixture_pairs!=pairs:status='FIXTURE_SCORE_MISMATCH'
     else:status='ROUND_ROBIN_CROSSCHECKED_UNVERIFIED'
   # A table has no season key. If the identical full schedule matches multiple years, reject below.
  row.update(status=status,first=min(dates).isoformat() if dates else None,last=max(dates).isoformat() if dates else None)
  out.append(row)
 counts=collections.Counter(r['competition'] for r in out if r['status']=='ROUND_ROBIN_CROSSCHECKED_UNVERIFIED')
 for r in out:
  if r['status']=='ROUND_ROBIN_CROSSCHECKED_UNVERIFIED' and counts[r['competition']]>1:r['status']='AMBIGUOUS_TABLE_SEASON'
 return dict(schema=1,checkpoint=raw['checkpoint'],date=raw['date'],fixtures=len(raw['fixtures']),tables=len(raw['tables']),stages=len(raw['stages']),unknown_fixture_rows=unknown,groups=out,counts=dict(collections.Counter(r['status'] for r in out)),warnings=raw['warnings'],season_closure_verified=False,write_authorized=False)

def classify_preview(cal,report,proposal):
 if cal['checkpoint']!=report['checkpoint'] or cal['date']!=report['end'] or report['write_authorized'] is not False or cal['write_authorized'] is not False:raise ValueError('Mismatched or unsafe preview')
 idx={(r['competition'],r['season_start']):r['status'] for r in cal['groups']}
 c=collections.Counter(); result=[]
 for r in proposal['rows']:
  if r.get('write_authorized') is not False:raise ValueError('Unsafe proposal')
  if r['status']!='preview_only':continue
  status=idx.get((r['competition'],r['season_start']),'NO_CALENDAR')
  c[status]+=1;result.append(dict(uid=r['uid'],competition=r['competition'],season_start=r['season_start'],evidence=status,delta_ca=r['delta_ca'],delta_pa=r['delta_pa'],write_authorized=False))
 return dict(checkpoint=cal['checkpoint'],counts=dict(c),evaluated=len(result),rows=result,season_closure_verified=False,write_authorized=False)

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('raw',type=Path);p.add_argument('out',type=Path);p.add_argument('--preview',type=Path);a=p.parse_args();verify_motor();a.out.mkdir(exist_ok=False,parents=True)
 cal=review(json.loads(a.raw.read_text(encoding='utf-8')))
 (a.out/'evidencia.json').write_text(json.dumps(cal,ensure_ascii=False,indent=2),encoding='utf-8')
 if a.preview:
  prev=classify_preview(cal,*[json.loads((a.preview/n).read_text(encoding='utf-8')) for n in ('informe.json','propuesta.json')]);(a.out/'evaluaciones_evidencia.json').write_text(json.dumps(prev,ensure_ascii=False),encoding='utf-8')
 print(cal['counts'])
if __name__=='__main__':main()
