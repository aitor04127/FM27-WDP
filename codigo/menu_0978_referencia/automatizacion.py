"""Read-only coordinator, WDP 0.9.29. No memory writes, no UI authorization."""
import argparse, csv, datetime as dt, json, os, subprocess, tempfile, time
from collections import defaultdict, Counter
from pathlib import Path
from contextlib import closing
from registro import connect, identify, snapshot_state, sha_file, history, ancestors, DB, date_valid
from verificar_partida import BUILD


def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=path.parent, delete=False) as f:
        tmp=Path(f.name); json.dump(value,f,ensure_ascii=False,indent=2)
    try: os.replace(tmp,path)
    finally: tmp.unlink(missing_ok=True)


def closed_state(status, **extra):
    return dict(status=status,native_save_identity_verified=False,season_closure_verified=False,
                ui_authorized=False,write_authorized=False,**extra)


class SaveWatcher:
    """Two unchanged polls before hashing; invalidates a changed/deleted path immediately."""
    def __init__(self): self.entries={}
    def scan(self,c,folder):
        if not folder.is_dir(): self.entries.clear(); raise ValueError('Save directory unavailable')
        out=[]; seen=set()
        for p in sorted(folder.iterdir()):
            if p.suffix.lower()!='.fm': continue
            try:
                if not p.is_file(): continue
                k=str(p.resolve()); seen.add(k); s=p.stat(); sig=(s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_ino)
                prior=self.entries.get(k)
                if prior is None or prior[0]!=sig:
                    self.entries[k]=(sig,None); out.append(dict(path=k,status='WAITING_STABLE_FILE')); continue
                sha=prior[1]
                if sha is None:
                    sha,end=sha_file(p)
                    if (end.st_size,end.st_mtime_ns,end.st_ctime_ns,end.st_ino)!=sig: raise ValueError('Changed during scan')
                    self.entries[k]=(sig,sha)
                ck=c.execute('SELECT career,date FROM checkpoint WHERE sha=?',(sha,)).fetchone()
                out.append(dict(path=k,sha=sha,status='REGISTERED_FILE' if ck else 'UNREGISTERED_FILE',career=ck['career'] if ck else None,date=ck['date'] if ck else None))
            except (OSError,ValueError):
                self.entries.pop(str(p.resolve()),None);out.append(dict(path=str(p),status='UNREADABLE_OR_CHANGING'))
        self.entries={k:v for k,v in self.entries.items() if k in seen}
        return out


def resolve(c,first,second,files):
    """Two complete matching reads, same load counter. Still no proof of native file identity."""
    try:
        if first.get('saves_loaded')!=second.get('saves_loaded') or snapshot_state(first)!=snapshot_state(second):
            return closed_state('STATE_CHANGED_DURING_READ')
        r=identify(c,second)
    except (ValueError,TypeError,KeyError,AttributeError): return closed_state('INVALID_OR_UNSUPPORTED_SNAPSHOT')
    if r['status']!='KNOWN_POPULATION_STATE': return closed_state(r['status'],date=r['date'],count=r['count'])
    ck=r['matches'][0]; sha=ck['sha']
    matching=[x['path'] for x in files if x['status']=='REGISTERED_FILE' and x['sha']==sha]
    if not matching: return closed_state('KNOWN_STATE_FILE_NOT_FOUND',date=r['date'],count=r['count'])
    enabled=bool(c.execute('SELECT enabled FROM career WHERE id=?',(ck['career'],)).fetchone()[0]); hist=history(c,sha)
    preview=[dict(x) for x in c.execute('SELECT season,motor FROM preview WHERE checkpoint=?',(sha,))]
    return closed_state('KNOWN_STATE_READ_ONLY',checkpoint=sha,career=ck['career'],date=r['date'],count=r['count'],
           candidate_files=matching,local_enabled=enabled,history_count=len(hist),history_seasons=sorted({x['season'] for x in hist}),preview=preview,
           scheduling_status='WAITING_VERIFIED_NATIVE_IDENTITY_AND_CLOSURE' if enabled else 'DISABLED')


def calendar_review(fixtures,game_date):
    """Evidence only. Completion of observed fixtures is NOT competition closure."""
    date_valid(game_date); today=dt.date(game_date//10000,game_date//100%100,game_date%100)
    groups=defaultdict(list); unknown=0
    for stage,comp,date,season,home,away,played in fixtures:
        if type(comp) is not int or type(season) is not int or type(played) is not bool:
            unknown+=1; continue
        d=dt.date.fromisoformat(date); groups[comp,season].append((stage,d,home,away,played))
    out=[]
    for (comp,season),rows in sorted(groups.items()):
        pending=sum(not r[4] for r in rows); future=sum(r[1]>today for r in rows)
        status='PENDING_FIXTURES' if pending or future else 'OBSERVED_FIXTURES_COMPLETE_UNVERIFIED'
        out.append(dict(competition=comp,season_start=season,observed=len(rows),unplayed=pending,future=future,stages=len({r[0] for r in rows}),last_observed=max(r[1] for r in rows).isoformat(),status=status,season_closure_verified=False))
    return dict(game_date=game_date,unknown_rows=unknown,groups=out,counts=dict(Counter(r['status'] for r in out)),write_authorized=False)


def single_pid():
    r=subprocess.run(['tasklist','/FI','IMAGENAME eq fm.exe','/FO','CSV','/NH'],capture_output=True,text=True,check=True,timeout=10,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    pids=[int(row[1]) for row in csv.reader(r.stdout.splitlines()) if len(row)>1 and row[0].lower()=='fm.exe' and row[1].isdigit()]
    if len(pids)!=1 or pids[0]<=0:raise ValueError('Se requiere exactamente un proceso fm.exe')
    return pids[0]


def probe(exe,pid=None):
    if not exe.is_file() or exe.name.lower()!='fmlibre-probe.exe': raise ValueError('Invalid probe path')
    if pid is None:pid=single_pid()
    if type(pid) is not int or pid<=0:raise ValueError('PID explicito invalido')
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'snapshot.json'
        r=subprocess.run([str(exe.resolve()),'--pid',str(pid),'dynamic-potential','--out',str(p)],capture_output=True,encoding='utf-8',errors='replace',timeout=120,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if r.returncode or not p.is_file():
            detail=(r.stderr.strip() or r.stdout.strip())[-500:]
            raise ValueError(f'Probe lectura fallo ({r.returncode}): {detail}')
        return json.loads(p.read_text(encoding='utf-8-sig'))


def watch(db,folder,exe,output,interval):
    # Separate output from the v0.9.23 authorization path. Never publishes a token.
    watcher=SaveWatcher()
    try:
        with closing(connect(db)) as c:
            while True:
                atomic_json(output,closed_state('CHECKING'))
                try:
                    files=watcher.scan(c,folder)
                    first=probe(exe);second=probe(exe)
                    # Observe the files again; don't retain candidates that changed during reads.
                    files=watcher.scan(c,folder)
                    state=resolve(c,first,second,files)
                    state['file_catalog']=files
                except (OSError,ValueError,subprocess.SubprocessError) as e: state=closed_state('WAITING_OR_READ_FAILED',error=type(e).__name__)
                state['observed_utc']=dt.datetime.now(dt.timezone.utc).isoformat()
                atomic_json(output,state);print(state['status'],flush=True);time.sleep(interval)
    finally: atomic_json(output,closed_state('STOPPED'))


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--db',type=Path,default=DB);s=p.add_subparsers(dest='cmd',required=True)
    a=s.add_parser('watch');a.add_argument('folder',type=Path);a.add_argument('probe',type=Path);a.add_argument('--output',type=Path,default=Path(__file__).parent/'estado_coordinador.json');a.add_argument('--interval',type=int,default=60)
    a=s.add_parser('calendar');a.add_argument('calendar',type=Path);a.add_argument('date',type=int);a.add_argument('output',type=Path)
    a=p.parse_args()
    if a.cmd=='calendar': atomic_json(a.output,calendar_review(json.loads(a.calendar.read_text())['fixtures'],a.date))
    else:
        if a.interval<30 or a.output.name.lower() in ('session_authorization.json','session_challenge.json'): p.error('Unsafe interval or output')
        watch(a.db,a.folder,a.probe,a.output,a.interval)
if __name__=='__main__':main()
