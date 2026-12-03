"""Offline audit of stored partial LOAD receipts. No game, no writer, no new ledger.
The receipt checksum detects accidental corruption, not authenticity or current state.
"""
import argparse
import hashlib
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent/'codigo/menu_0982'))
from diagnostico_sesion import encoded
from identidad_carrera import FLAGS
from identidad_multifactor import profile_key
from fecha_anual import candidate_calendar
from estado_ciclo_copia import inspect_candidate_cycle
from registro import hex_valid, date_valid


def audit(reg, observations, settings, copy_ledger=None):
    results=[]
    for digest,sha,raw in observations.execute('SELECT digest,sha,receipt_json FROM partial_load ORDER BY digest'):
        try:
            r=json.loads(raw);hex_valid(sha);hex_valid(digest)
            if hashlib.sha256(encoded(r)).hexdigest()!=digest or r['sha']!=sha:
                raise ValueError('Huella de recibo incorrecta')
            if type(r['schema']) is not int or r['schema']!=1 or r['scope']!='partial_load_advisory_only' or any(type(r.get(k)) is not type(v) or r[k]!=v for k,v in FLAGS.items()):
                raise ValueError('Recibo inseguro')
            if r['origin'] not in ('CLI_MULTIFACTOR_READ_ONLY','MENU_MULTIFACTOR_READ_ONLY') or r['event']['operation']!='LOAD':
                raise ValueError('Origen no admitido')
            cov=r['coverage'];m,u,n=(cov[k] for k in ('matched','undecoded','players'))
            if any(type(x) is not int for x in (m,u,n)) or m<0 or u<=0 or n!=m+u or m*100<95*n:
                raise ValueError('Cobertura invalida')
            p=r['profile'];date=date_valid(r['date']);word=r['word']
            if type(word) is not int or not 0<word<2**32 or (p['sha'],p['date'],p['disk_word_candidate'],p['source'])!=(sha,date,word,'disk_summary_not_live'):
                raise ValueError('Perfil no vinculado')
            ss,_=profile_key(p)
            if p['configuration_hash']!=hashlib.sha256(json.dumps(ss,ensure_ascii=False,separators=(',',':')).encode()).hexdigest():
                raise ValueError('Huella de configuracion incorrecta')
            calendar=candidate_calendar(reg,r.get('career_candidate'),sha,date,settings)
            results.append(dict(receipt_digest=digest,source=r['origin'],coverage=cov,calendar=calendar,
                                experimental_cycle=inspect_candidate_cycle(copy_ledger,reg,calendar)))
        except (ValueError,TypeError,KeyError,AttributeError,OverflowError) as e:
            results.append(dict(receipt_digest=digest,status='BLOCKED_RECEIPT',error=str(e)[:250]))
    return dict(status='HISTORICAL_CANDIDATE_CALENDAR_AUDIT_ONLY',live_state_verified=False,receipts=results,**FLAGS)


def ro(path):
    db=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True);db.row_factory=sqlite3.Row;db.execute('PRAGMA query_only=ON');return db


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--registry',type=Path,required=True);p.add_argument('--observations',type=Path,required=True);p.add_argument('--settings',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--copy-ledger',type=Path);a=p.parse_args()
    if a.output.exists():p.error('El informe debe ser nuevo')
    with closing(ro(a.registry)) as reg,closing(ro(a.observations)) as obs:
        r=audit(reg,obs,a.settings,a.copy_ledger)
    with a.output.open('x',encoding='utf-8') as f:json.dump(r,f,indent=2,ensure_ascii=True)
    print(json.dumps(r,indent=2,ensure_ascii=True))
    return 0

if __name__=='__main__':raise SystemExit(main())
