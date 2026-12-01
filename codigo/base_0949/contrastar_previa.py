"""Compare a fresh preview's candidate identities with a read-only native snapshot."""
import argparse,json
from pathlib import Path
BUILD='size of image 0x1849a000, link timestamp 0x6aff57a2'
def contrast(data,report,snapshot):
 if snapshot['schema']!=1 or snapshot['build']!=BUILD or snapshot['game_date']!=int(report['end'].replace('-','')) or len(snapshot['players'])!=report['players']:raise ValueError('Snapshot incompatible')
 by={p['uid']:p for p in snapshot['players']}
 if len(by)!=len(snapshot['players']):raise ValueError('UID nativo duplicado')
 seen=set();bad=[]
 for x in data['rows']+data['inactivity_candidates']:
  u=x['uid'];p=by.get(u);d=p['dateOfBirth'] if p else None
  if u in seen:raise ValueError('UID candidato duplicado')
  seen.add(u)
  if not p or not d or (x['birth'],x['ca'],x['pa'])!=(f"{d['year']:04d}-{d['month']:02d}-{d['day']:02d}",p['currentAbility'],p['potentialAbility']):bad.append(u)
 return dict(status='CANDIDATES_MATCH' if not bad else 'MISMATCH',candidates=len(seen),matched=len(seen)-len(bad),mismatch=len(bad),examples=bad[:10],native_save_identity_verified=False,season_closure_verified=False,write_authorized=False)
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('preview',type=Path);p.add_argument('snapshot',type=Path);a=p.parse_args();load=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
 r=contrast(load(a.preview/'entrada.json'),load(a.preview/'informe.json'),load(a.snapshot));print(json.dumps(r,indent=2));return 0 if r['status']=='CANDIDATES_MATCH' else 1
if __name__=='__main__':raise SystemExit(main())
