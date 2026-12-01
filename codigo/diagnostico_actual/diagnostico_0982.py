"""Independent read-only diagnostics. No writes to FM, installed menu, or its databases."""
import collections, datetime as dt, hashlib, json, os, subprocess, sys, tempfile, time
from pathlib import Path
ROOT=Path(__file__).resolve().parent
DEFAULT=Path(r'C:\Program Files (x86)\Steam\steamapps\common\Football Manager 27')
PROBE='e43159f56e2a69dbf60dc046f82be4bf71068738a170a26f9e957ed59ee4d26c'
ENGINE='c44a755597e378f67c566c202de4eee6ad4a59703f0999a1e59245a7184122b5'
SAVES={'GIRONA_TEST_MUNDIAL_v086.fm':'90ba374e90967833f927f1aaaa6ef84b1f67c250e2270cf7563d087ca9d106f6','GIRONA_TEST_2028v086.fm':'0680bef63fb5ddf37a26504c130d0f52e1aa8811623fce4a2897f95d1c3a9af6'}

def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()

def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))

def require(ok,message):
    if not ok:raise ValueError(message)

def execute(cmd,timeout):
    t=time.monotonic()
    try:
        p=subprocess.run([str(x) for x in cmd],capture_output=True,encoding='utf-8',errors='replace',timeout=timeout,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        return dict(exit=p.returncode,stdout=p.stdout[-100000:],stderr=p.stderr[-100000:],seconds=round(time.monotonic()-t,2))
    except subprocess.TimeoutExpired as e:
        def decode(v):return (v.decode('utf-8','replace') if isinstance(v,bytes) else v or '')[-100000:]
        return dict(exit=None,timeout=True,stdout=decode(e.stdout),stderr=decode(e.stderr),seconds=round(time.monotonic()-t,2))

def inventory(folder):
    result={}
    for p in sorted(folder.iterdir()):
        if p.suffix.lower()!='.fm':continue
        before=p.stat();h=sha(p);after=p.stat()
        require((before.st_size,before.st_mtime_ns,before.st_ctime_ns)==(after.st_size,after.st_mtime_ns,after.st_ctime_ns),'Archivo modificado durante inventario: '+p.name)
        result[p.name]=h
    return result

def index(s):
    rows=s['players'];out={};bad=0;duplicates=0
    for p in rows:
        u=p.get('uid')
        if type(u) is not int or u<=0:bad+=1;continue
        if u in out:duplicates+=1;continue
        out[u]=p
    invalid=sum(not (type(p.get('currentAbility')) is int and type(p.get('potentialAbility')) is int and 1<=p['currentAbility']<=p['potentialAbility']<=200) for p in out.values())
    return out,dict(count=len(rows),unique=len(out),invalid_uid=bad,duplicates=duplicates,invalid_ability=invalid)

def difference(a,b):
    x,ax=index(a);y,by=index(b);fields=collections.Counter();samples=[];changed=0
    for u in sorted(x.keys() & y.keys()):
        d=sorted(k for k in x[u].keys()|y[u].keys() if k not in x[u] or k not in y[u] or x[u][k]!=y[u][k])
        if d:
            changed+=1;fields.update(d)
            if len(samples)<20:samples.append(dict(uid=u,fields=d))
    metadata={k:[a.get(k),b.get(k)] for k in ('schema','build','game_date','saves_loaded') if a.get(k)!=b.get(k)}
    return dict(first=ax,second=by,missing=len(x.keys()-y.keys()),added=len(y.keys()-x.keys()),changed_players=changed,changed_fields=dict(fields),examples=samples,metadata_changes=metadata,identical=not (metadata or changed or x.keys()!=y.keys() or ax['duplicates'] or by['duplicates'] or ax['invalid_uid'] or by['invalid_uid'] or ax['invalid_ability'] or by['invalid_ability']))

def capture(exe,folder):
    before=read(folder/'menu_sesion.json');pid=before['pid']
    require(type(pid) is int and pid>0,'PID no valido')
    with tempfile.TemporaryDirectory() as t:
        path=Path(t)/'snapshot.json'
        r=execute([exe,'--pid',pid,'dynamic-potential','--out',path],120)
        after=read(folder/'menu_sesion.json')
        r['session_before']=before;r['session_after']=after
        if r['exit']!=0 or not path.is_file():return r,None
        s=read(path);r['snapshot']={k:s.get(k) for k in ('schema','build','game_date','saves_loaded')};r['population']=index(s)[1]
        r['same_session']=all(before.get(k)==after.get(k) for k in ('pid','nonce','loads')) and s.get('saves_loaded')==after.get('loads')
        return r,s

def safe_capture(exe,folder):
    try:return capture(exe,folder)
    except Exception as e:
        import traceback
        return dict(error=str(e),traceback=traceback.format_exc()),None

def main():
    stamp=dt.datetime.now().strftime('%Y%m%d_%H%M%S_%f');out=ROOT/('diagnostico_motor_0982_'+stamp+'.json')
    report=dict(schema=1,tool='WDP diagnostic engine and population 0982',game_writes=0,menu_changes=0,write_authorized=False,status='INCOMPLETE')
    try:
        g=DEFAULT
        if not (g/'fm.exe').is_file():g=Path(input('Ruta de instalacion FM27: ').strip().strip('"'))
        f=g/'BepInEx'/'plugins'/'FM27WDPMenu';cfg=read(f/'menu_config.json');exe=Path(cfg['probe']);python=Path(cfg['python']);saves=Path(cfg['saves']);engine=f/'wdp0969_engine'/'integrado_0969.py'
        require(exe.name.lower()=='fmlibre-probe.exe' and sha(exe)==PROBE,'Lector de solo lectura desconocido; bloqueado')
        require(sha(engine)==ENGINE,'Motor de referencia distinto; bloqueado')
        require(python.is_file(),'Python configurado no localizado')
        report['state_before']=read(f/'menu_estado.json')
        report['inventory_before']=inventory(saves)
        require(all(report['inventory_before'].get(n)==h for n,h in SAVES.items()),'Los dos guardados originales no coinciden con la referencia')
        print('1/3: dos lecturas del juego, sin modificarlo. Mantener FM en primer plano.',flush=True)
        report['live_first'],a=safe_capture(exe,f);report['live_second'],b=safe_capture(exe,f)
        if a is not None and b is not None:report['consecutive']=difference(a,b)
        print('2/3: comprobar el motor y registrar el error completo, si aparece.',flush=True)
        report['python_reader']=execute([python,'-c','import sys,importlib.metadata as m,hashlib,pathlib; import fmsave; import fmsave.readers.span as s; print(sys.version); print(m.version("fmsave")); print(s.__file__); print(hashlib.sha256(pathlib.Path(s.__file__).read_bytes()).hexdigest())'],30)
        with tempfile.TemporaryDirectory() as t:
            result=Path(t)/'evaluation.json';base,current=(saves/n for n in SAVES)
            report['engine']=execute([python,engine,base,current,result],600)
            if report['engine']['exit']==0 and result.is_file():
                r=read(result);report['engine']['result_summary']={k:r.get(k) for k in ('version','mode','write_authorized','native_save_identity_verified','season_closure_verified')};report['engine']['result_summary']['annual']=r['annual']['summary']
        print('3/3: contraste final de los archivos y del juego.',flush=True)
        report['live_final'],c=safe_capture(exe,f)
        if b is not None and c is not None:report['across_engine']=difference(b,c)
        report['inventory_after']=inventory(saves);report['inventory_unchanged']=report['inventory_before']==report['inventory_after'];report['state_after']=read(f/'menu_estado.json');report['status']='DIAGNOSTIC_COMPLETE'
    except Exception as e:
        import traceback
        report['error']=str(e);report['traceback']=traceback.format_exc()
    out.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Informe:',out,flush=True)
    return 0 if report['status']=='DIAGNOSTIC_COMPLETE' else 1
if __name__=='__main__':raise SystemExit(main())
