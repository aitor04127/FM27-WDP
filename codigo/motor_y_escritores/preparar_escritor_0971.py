"""Compile a separate single-PA reversible test executable. Never runs it or accesses FM."""
import datetime, hashlib, os, shutil, subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parent
SRC=ROOT/'native_source'

def find_cargo():
    p=shutil.which('cargo')
    if p:return p
    p=Path.home()/'.cargo'/'bin'/'cargo.exe'
    return str(p) if p.is_file() else None

def main():
    stamp=datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    log=ROOT/f'compilacion_0971_{stamp}.log'
    with log.open('x',encoding='utf-8') as f:
        def msg(s):
            print(s,flush=True);f.write(s+'\n');f.flush()
        try:
            if os.name!='nt':raise RuntimeError('Se requiere Windows para compilar este ejecutable de prueba')
            cargo=find_cargo()
            if not cargo:raise RuntimeError('Cargo no encontrado. No se ha instalado nada. Envia este log.')
            target=ROOT/'build_0971'
            env=dict(os.environ,CARGO_TARGET_DIR=str(target))
            def run(args):
                msg('> cargo '+' '.join(args))
                r=subprocess.run([cargo,*args],cwd=SRC,env=env,stdout=f,stderr=subprocess.STDOUT)
                f.flush()
                if r.returncode:raise RuntimeError(f'Cargo devolvio {r.returncode}')
            run(['--version'])
            msg('Compilando y comprobando las restricciones del escritor de ensayo...')
            run(['test','--locked','-p','fmlibre-probe','wdp_generic::tests::pa_only_gate','--','--exact'])
            # Refuse a filtered run that silently selected no tests.
            f.flush()
            output=log.read_text(encoding='utf-8',errors='replace')
            if '1 passed; 0 failed' not in output or 'pa_only_gate ... ok' not in output:raise RuntimeError('No consta la prueba exacta superada')
            run(['build','--locked','--release','-p','fmlibre-probe'])
            binary=target/'release'/'fmlibre-probe.exe'
            if not binary.is_file():raise RuntimeError('No se genero el ejecutable Windows esperado')
            dst=ROOT/'wdp-ensayo-0971.exe'
            if dst.exists():raise RuntimeError('Ya existe wdp-ensayo-0971.exe; no se sobrescribe')
            with binary.open('rb') as a,dst.open('xb') as b:shutil.copyfileobj(a,b)
            msg('SHA256: '+hashlib.sha256(dst.read_bytes()).hexdigest())
            msg('BUILD_OK_TEST_ONLY; ejecutable NO ejecutado; ninguna escritura en FM')
            return 0
        except Exception as e:
            msg('BUILD_BLOCKED: '+str(e));return 1
        finally:print('Informe:',log,flush=True)
if __name__=='__main__':raise SystemExit(main())
