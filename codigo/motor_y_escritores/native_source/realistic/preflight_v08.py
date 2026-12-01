"""Prepare a read-only native preflight manifest. This is NOT a write plan or authorization."""
import argparse, json, sys
from pathlib import Path
from collections import Counter, defaultdict
from extract_v07 import crossmatch, unique_players, digest, dump, birth
from world_v08 import read_rows, read_json

def manifest(players, rows, report, snapshot, source_hash):
    if report.get('mode')!='hypothetical_read_only' or report.get('write_authorized') is not False or report.get('source_sha256')!=source_hash: raise ValueError('Informe no valido para diagnostico')
    if snapshot.get('schema')!=1 or type(snapshot.get('saves_loaded')) is not int or not isinstance(snapshot.get('build'),str) or not snapshot['build']: raise ValueError('Snapshot incompleto')
    game_date=int(report['game_date'].replace('-',''))
    matches,counts=crossmatch(players,snapshot,game_date)
    match={r['reader_uid']:r['live_uid'] for r in matches if r['status']=='candidate_match'}
    entries=[]; skipped=Counter(); seen=set()
    for r in rows:
        uid=r['reader_uid']
        if uid in seen or uid not in players: raise ValueError('Vista previa con UID duplicado o desconocido')
        seen.add(uid)
        if r['status']!='hypothetical_preview': continue
        p=players[uid]
        if uid not in match: skipped['no_live_match']+=1; continue
        if (r['uid'],r['ca'],r['pa'],birth(r['birth_date']))!=(p['unique_id'],p['ca'],p['pa'],birth(p['birth_date'])): raise ValueError('Vista previa no coincide con los datos originales')
        if r.get('write_authorized') is not False or r.get('season_closed') is not False: raise ValueError('Vista previa modificada')
        ca,pa,nc,np=(r[k] for k in ('ca','pa','new_ca','new_pa'))
        if not (all(type(v) is int for v in (ca,pa,nc,np)) and 1<=ca<=pa<=200 and 1<=nc<=np<=200 and np>=ca and -3<=nc-ca<=3 and -5<=np-pa<=8): raise ValueError('Cambio fuera de limites')
        if (ca,pa)==(nc,np): skipped['no_change']+=1; continue
        d=birth(p['birth_date']); entries.append(dict(uid=match[uid],birth_date=int(d.replace('-','')),age=p['age'],ca=ca,pa=pa,new_ca=nc,new_pa=np))
    if len(seen)!=len(players): raise ValueError('Vista previa incompleta')
    return dict(schema=1,mode='diagnostic_only',write_authorized=False,season_closure_verified=False,source_sha256=source_hash,game_date=game_date,build=snapshot['build'],saves_loaded=snapshot['saves_loaded'],players=entries,identity_counts=counts,skipped=dict(skipped))

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('extraction',type=Path); p.add_argument('preview',type=Path); p.add_argument('snapshot',type=Path); p.add_argument('save',type=Path); p.add_argument('out',type=Path); a=p.parse_args()
    sha=digest(a.save); d=read_json(a.extraction/'diagnostico.json'); r=read_json(a.preview/'report.json')
    if d['sha256']!=sha or d['game_date']!=r['game_date'] or d['build']!=r['build']: p.error('Fuentes distintas')
    players=unique_players(read_rows(a.extraction/'players.jsonl')); m=manifest(players,read_rows(a.preview/'preview.jsonl'),r,read_json(a.snapshot),sha)
    if digest(a.save)!=sha: raise ValueError('Partida modificada durante el diagnostico')
    dump(a.out,m); print(json.dumps({k:v for k,v in m.items() if k!='players'}|{'players':len(m['players'])},ensure_ascii=False,indent=2))
if __name__=='__main__': sys.exit(main())
