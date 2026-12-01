"""General PA persistence audit. Read-only inputs, experimental receipt only.
This does not prove which save is loaded or authorize any production writer.
"""
import argparse
import datetime as dt
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from collections import Counter
from registro_diario_nativo import checked_plan, check_preflight, classify_journal
from transaccion_anual import birth, native_digest, require
from registro_0980 import canonical
from extraer_temporada import BUILD as SAVE_BUILD, sha, read_save, unique


def disk_audit(plan, before, after):
    checked_plan(plan)
    return _disk_audit(plan,before,after)

def _disk_audit(plan,before,after):
    date=dt.datetime.strptime(str(plan['date']), '%Y%m%d').date().isoformat()
    require(before['game_date']==after['game_date']==date and before['build']==after['build']==SAVE_BUILD,'Fecha/build de disco distinto')
    require(before['sha']==plan['checkpoint'] and after['sha']!=before['sha'],'Origen o resultado de disco distinto')
    x,y=unique(before['players']),unique(after['players'])
    require(len(before['players'])==len(after['players']) and x.keys()==y.keys() and bool(x),'Poblacion de disco distinta')
    # Fail on changes in the set of discarded records as well. Unknown identities
    # cannot prove full native coverage; compare their decoded values as a multiset.
    def excluded(rows, included):
        return Counter((p.get('uid'),p.get('birth'),p.get('ca'),p.get('pa'),p.get('reader')) for p in rows if p.get('uid') not in included)
    require(excluded(before['players'],x)==excluded(after['players'],y),'Registros no identificados distintos')
    live={p['uid']:(birth(p),p['currentAbility'],p['potentialAbility']) for p in plan['baseline']}
    expect=dict(live)
    for t in plan['changes']:expect[t['uid']]=(t['birth'],t['ca'],t['new_pa'])
    def disk_row(p): return (int(p['birth'].replace('-','')),p['ca'],p['pa'])
    require(x.keys()<=live.keys() and len(x)*100>=95*len(live),'Cobertura disco/nativo insuficiente o UID ajeno')
    targets={t['uid'] for t in plan['changes']}
    require(targets<=x.keys(),'Objetivo no decodificado en disco')
    require(all(disk_row(p)==live[u] for u,p in x.items()),'Origen no coincide con plan nativo')
    require(all(disk_row(p)==expect[u] for u,p in y.items()),'Resultado no coincide con plan nativo')
    diffs={u for u in x if disk_row(x[u])!=disk_row(y[u])}
    require(diffs==targets,'Diferencias fuera del plan')
    require(before.get('warnings',{})==after.get('warnings',{}),'Advertencias del lector cambiaron')
    ds=[t['new_pa']-t['pa'] for t in plan['changes']]
    return dict(matched=len(x),native_players=len(live),native_not_decoded=len(live)-len(x),changed=len(diffs),ca_changes=0,up=sum(d>0 for d in ds),down=sum(d<0 for d in ds),net_pa=sum(ds),warnings=after.get('warnings',{}))


def audit_trial(plan, receipt, journal, report, staging, original, result, *, reader=read_save):
    """Audit completed disposable evidence; staging opened read-only by caller.
    Live recarga is reported by the Windows runner, not independently witnessed here.
    """
    checked_plan(plan);check_preflight(plan,receipt)
    require(classify_journal(plan,journal)=='HELD_PENDING_PERSISTENCE','Diario no confirma escritura completa')
    require(report.get('status')=='BETA_COPY_PERSISTENCE_VERIFIED' and report.get('stage')=='complete' and report.get('plan_sha')==plan['plan_sha'] and report.get('game_writes')==len(plan['changes']) and report.get('date')==plan['date'] and report.get('checkpoint')==plan['checkpoint'] and all(report.get(k) is True for k in ('writer_started','originals_unchanged','copy_unchanged','result_live_verified','duplicate_blocked')) and all(report.get(k) is False for k in ('production_eligible','write_authorized','permanent_write_authorized','native_save_identity_verified')),'Informe de ensayo incompleto')
    require(staging.execute('PRAGMA integrity_check').fetchone()[0]=='ok','SQLite dañado')
    row=staging.execute('SELECT plan,preflight,state,journal FROM native_annual_staging WHERE career=? AND cycle_year=? AND plan_sha=?',(plan['career'],plan['cycle_year'],plan['plan_sha'])).fetchone()
    require(row is not None and tuple(row)==(canonical(plan),canonical(receipt),'HELD_PENDING_PERSISTENCE',canonical(journal)),'Reserva/diario no coinciden')
    h1,h2=sha(original),sha(result)
    require(h1==plan['checkpoint'] and h2==report.get('result_sha') and h1!=h2,'Huellas de guardados incompatibles')
    a,b=reader(original,False),reader(result,False)
    require((a['sha'],b['sha'])==(h1,h2),'Lecturas de guardados distintas')
    disk=_disk_audit(plan,a,b)
    require(all(report['disk'].get(k)==disk[k] for k in ('matched','changed','net_pa')),'Informe de disco distinto')
    require((sha(original),sha(result))==(h1,h2),'Guardados modificados durante auditoria')
    return dict(schema=1,status='DISPOSABLE_PERSISTENCE_AUDITED',career=plan['career'],cycle_year=plan['cycle_year'],plan_sha=plan['plan_sha'],checkpoint=h1,result_sha=h2,disk=disk,preflight_sha=native_digest(receipt),journal_sha=native_digest(journal),report_sha=native_digest(report),live_reload_reported=True,native_save_identity_verified=False,production_eligible=False,applied=False,write_authorized=False,game_writes=0)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('plan','preflight','journal','report','staging','original','result','output'):p.add_argument('--'+key,type=Path,required=True)
    a=p.parse_args();load=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
    require(a.output.suffix.lower()=='.json','Salida JSON requerida')
    with closing(sqlite3.connect(a.staging.resolve().as_uri()+'?mode=ro',uri=True)) as c:
        r=audit_trial(load(a.plan),load(a.preflight),[json.loads(s) for s in a.journal.read_text(encoding='utf-8-sig').splitlines()],load(a.report),c,a.original,a.result)
    with a.output.open('x',encoding='utf-8') as f:json.dump(r,f,ensure_ascii=False,indent=2)
    print(r['status'])

if __name__=='__main__':main()
