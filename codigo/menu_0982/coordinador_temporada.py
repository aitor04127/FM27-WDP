"""WDP 0.9.43: opt-in external read-only evaluation worker for registered states.
Never infers lineage, never writes game memory, never publishes UI authorization.
"""
import argparse, datetime as dt, json, sqlite3, time
from pathlib import Path
from contextlib import closing
from automatizacion import SaveWatcher, resolve, probe, atomic_json, closed_state
from registro import connect, ancestors, sha_file, snapshot_state, hex_valid
from extraer_temporada import verify_motor, read_save, prepare
from extraer_calendario import extract
from motor_equilibrio import run, stats
from cierre_competiciones import review
from planificador import scheduling_state
from contrastar_previa import contrast
from registro_previa import canonical, digest

VERSION='0.9.43'
def day(v): return dt.date(v//10000,v//100%100,v%100)

def registered_path(files, sha):
    paths=sorted(x['path'] for x in files if x['status']=='REGISTERED_FILE' and x['sha']==sha)
    return Path(paths[0]) if paths else None

def choose_baseline(c,state,files,*,annual=False):
    chain=ancestors(c,state['checkpoint']); cur=chain[0]
    if cur['career']!=state['career'] or cur['date']!=state['date'] or cur['count']!=state['count']:
        raise ValueError('Estado no corresponde al registro')
    previous=cur['date']; candidates=[]
    for index,r in enumerate(chain[1:]):
        if r['career']!=cur['career'] or r['build']!=cur['build'] or r['date']>previous:
            raise ValueError('Cadena de ascendencia incompatible')
        previous=r['date']; days=(day(cur['date'])-day(r['date'])).days
        p=registered_path(files,r['sha'])
        if 240<=days<=450 and p is not None: candidates.append((abs(days-365) if annual else -r['date'],index,r['sha'],p))
    if not candidates:return None
    _,_,h,p=min(candidates);return h,p

def fresh(baseline,current):
    old=read_save(baseline,False);cur=read_save(current,True)
    data,_,report=prepare(old,cur);proposal=run(data)
    ev=[x for x in proposal['rows'] if x['status']=='preview_only']
    report.update(evaluated=len(ev),metrics=stats(ev),inactivity_held=sum(x['status']=='held_inactivity_unverified' for x in proposal['inactivity']))
    return dict(data=data,report=report,proposal=proposal,calendar=review(extract(current)))

def cache_open(path):
    c=sqlite3.connect(path);c.execute('CREATE TABLE IF NOT EXISTS evaluations(baseline TEXT, checkpoint TEXT, version TEXT, digest TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(baseline,checkpoint,version))');return c

def cache_get(c,b,h):
    r=c.execute('SELECT digest,payload FROM evaluations WHERE baseline=? AND checkpoint=? AND version=?',(b,h,VERSION)).fetchone()
    if r is None:return None
    if digest(r[1])!=r[0]:raise ValueError('Cache corrupta')
    return json.loads(r[1])

def cache_put(c,b,h,payload):
    raw=canonical(payload);d=digest(raw)
    with c:
        c.execute('INSERT OR IGNORE INTO evaluations VALUES(?,?,?,?,?)',(b,h,VERSION,d,raw))
        existing=c.execute('SELECT digest,payload FROM evaluations WHERE baseline=? AND checkpoint=? AND version=?',(b,h,VERSION)).fetchone()
        if existing!=(d,raw):raise ValueError('Conflicto de evaluaciones')

def same_session(a,b):
    return a['saves_loaded']==b['saves_loaded'] and snapshot_state(a)==snapshot_state(b)

def check_hash(path,expected):
    if sha_file(path)[0]!=expected:raise ValueError('Guardado modificado')

def tick(reg,cache,folder,watcher,read,extractor=fresh):
    verify_motor()
    files=watcher.scan(reg,folder)
    unknown=[x['path'] for x in files if x['status']=='UNREGISTERED_FILE']
    first=read();second=read();files=watcher.scan(reg,folder)
    unknown=[x['path'] for x in files if x['status']=='UNREGISTERED_FILE']
    state=resolve(reg,first,second,files)
    def result(status,**kw):
        return closed_state(status,unregistered_files=unknown,**kw)
    if state['status']!='KNOWN_STATE_READ_ONLY':return result(state['status'])
    h=hex_valid(state['checkpoint']);cid=state['career']
    context=dict(checkpoint=h,career=cid,date=state['date'],players=state['count'],history_count=state['history_count'])
    if state['local_enabled'] is not True:return result('DISABLED',**context)
    base=choose_baseline(reg,state,files)
    if base is None:return result('WAITING_REGISTERED_BASELINE',**context)
    b,baseline=base;current=registered_path(files,h)
    if current is None:return result('WAITING_REGISTERED_FILE',**context)
    check_hash(baseline,b);check_hash(current,h)
    payload=cache_get(cache,b,h);cached=payload is not None
    if not cached:payload=extractor(baseline,current)
    r=payload['report'];p=payload['proposal'];cal=payload['calendar']
    if r['baseline']!=b or r['checkpoint']!=h or r['start']!=day(ancestors(reg,b)[0]['date']).isoformat() or r['end']!=day(state['date']).isoformat() or r['players']!=state['count']:
        raise ValueError('Extraccion de otra partida')
    if any(v.get('write_authorized') is not False for v in (r,cal)) or r['season_closure_verified'] is not False or cal['season_closure_verified'] is not False:raise ValueError('Resultado inseguro')
    if any(x.get('write_authorized') is not False for x in p['rows']+p['inactivity']):raise ValueError('Propuesta insegura')
    summary=scheduling_state(state,cal,r,p)
    if summary['status']!='REVIEW_EVIDENCE_ONLY':raise ValueError('Planificador rechazo propuesta')
    if summary['evaluated']!=r['evaluated']:raise ValueError('Numero de propuestas incoherente')
    # Revalidate after extraction/cache read, including the registry setting.
    third=read();fourth=read();files=watcher.scan(reg,folder)
    if not same_session(second,third) or not same_session(third,fourth):return result('STATE_CHANGED_DURING_EXTRACTION',**context)
    after=resolve(reg,third,fourth,files)
    if after.get('checkpoint')!=h or after.get('local_enabled') is not True:return result('STATE_OR_SETTING_CHANGED',**context)
    check_hash(baseline,b);check_hash(current,h)
    report=contrast(payload['data'],r,fourth)
    if report['status']!='CANDIDATES_MATCH':return result('CANDIDATE_MISMATCH',**context)
    if not cached:cache_put(cache,b,h,payload)
    return result('PREVIEW_CACHED' if cached else 'PREVIEW_READY',**context,baseline=b,baseline_date=day(ancestors(reg,b)[0]['date']).isoformat(),evaluated=summary['evaluated'],crosschecked=summary['crosschecked'],held=summary['held'],proposed_fields_crosschecked=summary['proposed_fields_crosschecked'],candidates_matched=report['matched'],metrics=r['metrics'],inactivity_held=r['inactivity_held'])

def watch(db,folder,exe,out,interval):
    # Dedicated output folder; never overwrite active menu files or the history DB.
    if not db.is_file():raise ValueError('Registro existente requerido')
    if interval<30:raise ValueError('Intervalo minimo 30 segundos')
    out.mkdir(parents=True,exist_ok=True)
    marker=out/'wdp_0943_worker.marker'
    if not marker.exists():
        if any(out.iterdir()):raise ValueError('Usa una carpeta dedicada vacia')
        marker.write_text(VERSION,encoding='utf-8')
    if marker.read_text(encoding='utf-8')!=VERSION:raise ValueError('Carpeta incompatible')
    lock=out/'worker.lock'
    with lock.open('x') as f:f.write('Worker activo; no eliminar mientras este en ejecucion')
    watcher=SaveWatcher(); status=out/'estado_0943.json'
    try:
        with closing(sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)) as reg, closing(cache_open(out/'propuestas_0943.sqlite3')) as cache:
            reg.row_factory=sqlite3.Row
            while True:
                atomic_json(status,closed_state('CHECKING'))
                try:r=tick(reg,cache,folder,watcher,lambda:probe(exe))
                except Exception as e:r=closed_state('BLOCKED',error=type(e).__name__,detail=str(e)[:500])
                atomic_json(status,r);print(json.dumps(r,ensure_ascii=False),flush=True);time.sleep(interval)
    finally:
        try:atomic_json(status,closed_state('STOPPED'))
        finally:lock.unlink(missing_ok=True)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('db',type=Path);p.add_argument('folder',type=Path);p.add_argument('probe',type=Path);p.add_argument('output',type=Path);p.add_argument('--interval',type=int,default=120);a=p.parse_args();watch(a.db,a.folder,a.probe,a.output,a.interval)
if __name__=='__main__':main()
