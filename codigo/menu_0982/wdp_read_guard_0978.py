"""Bounded disk reader and read-only stage diagnostics for WDP 0.9.78."""
import json, os, subprocess, sys, tempfile, time
from pathlib import Path

class Trace:
    def __init__(self, path): self.path=Path(path)
    def __call__(self, stage, **fields):
        entry=dict(utc=int(time.time()),pid=os.getpid(),stage=stage,**fields)
        try:
            if self.path.exists() and self.path.stat().st_size>2_000_000:
                self.path.replace(self.path.with_suffix('.previous.log'))
            with self.path.open('a',encoding='utf-8') as f:
                f.write(json.dumps(entry,ensure_ascii=False)+'\n')
        except OSError: pass # Diagnostics must not change authorization or matching.

class BoundedDisk:
    def __init__(self, trace, *, budget=240, header_timeout=30, decode_timeout=120, clock=time.monotonic, runner=subprocess.run):
        self.trace=trace; self.deadline=clock()+budget; self.header_timeout=header_timeout; self.decode_timeout=decode_timeout; self.clock=clock; self.runner=runner
    def call(self, operation, path):
        path=Path(path); limit=min(self.header_timeout if operation in ('header','identity','context') else self.decode_timeout,self.deadline-self.clock())
        if limit<=0: raise TimeoutError('Presupuesto de lectura agotado: '+path.name)
        self.trace('disk_'+operation+'_start',file=path.name,limit=round(limit,1))
        try:
            with tempfile.TemporaryDirectory() as tmp:
                out=Path(tmp)/'result.json'
                proc=self.runner([sys.executable,str(Path(__file__).resolve()),'--child',operation,str(path),str(out)],capture_output=True,timeout=limit,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                if proc.returncode or not out.is_file(): raise ValueError('Lector aislado: '+path.name+' '+proc.stderr.decode('utf-8',errors='replace')[-250:])
                result=json.loads(out.read_text(encoding='utf-8'))
                if operation=='header' and type(result) is not int: raise ValueError('Cabecera invalida')
                if operation in ('decode','identity','context') and not isinstance(result,dict): raise ValueError('Decodificacion invalida')
            self.trace('disk_'+operation+'_ok',file=path.name)
            return result
        except subprocess.TimeoutExpired as e:
            self.trace('disk_'+operation+'_timeout',file=path.name)
            raise TimeoutError('Tiempo agotado en '+operation+': '+path.name) from e
        except Exception as e:
            self.trace('disk_'+operation+'_error',file=path.name,error=str(e)[:300]);raise
    def header(self,path): return self.call('header',path)
    def decode(self,path): return self.call('decode',path)
    def identity(self,path): return self.call('identity',path)
    def context(self,path): return self.call('context',path)

def traced_gate(trace):
    from identificar_guardado import make_guard,inventory
    def factory(reg,folder):
        disk=BoundedDisk(trace)
        def scan(p):
            trace('inventory_start');result=inventory(p);trace('inventory_ok',distinct=len(result));return result
        inner=make_guard(reg,folder,decode_file=disk.decode,read_header=disk.header,scan=scan)
        def guard(reader,state):
            trace('gate_start',initial=state is None)
            result=inner(reader,state)
            trace('gate_result',status=result['status'],uncertain=result.get('uncertain',[]))
            return result
        return guard
    return factory

if __name__=='__main__':
    if len(sys.argv)!=5 or sys.argv[1]!='--child' or sys.argv[2] not in ('header','decode','identity','context'): raise SystemExit(2)
    from identificar_guardado import header,decode
    from lectura_guardado import identity_metadata, context_metadata
    path=Path(sys.argv[3]);out=Path(sys.argv[4]);result={'header':header,'decode':decode,'identity':identity_metadata,'context':context_metadata}[sys.argv[2]](path)
    out.write_text(json.dumps(result,ensure_ascii=False),encoding='utf-8')
