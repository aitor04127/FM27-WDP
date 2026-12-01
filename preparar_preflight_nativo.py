"""Stage a no-trial-feature native executable, outside FM27. No installation."""
import argparse,json,os,shutil,subprocess,tempfile,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent
NATIVE=ROOT/'codigo/motor_y_escritores/native_source'

def build_readonly(output):
    output=Path(output)
    if os.name!='nt':raise ValueError('Compilacion nativa requiere Windows')
    if output.exists():raise ValueError('Salida ya existe')
    # Separate target dir avoids reusing the explicitly writable trial executable.
    with tempfile.TemporaryDirectory(prefix='wdp_native_ro_') as td:
        cmd=['cargo','build','--locked','--no-default-features','-p','wdp-annual-preflight','--target-dir',td]
        subprocess.run(cmd,cwd=NATIVE,check=True,timeout=1200)
        exe=Path(td)/'debug'/'wdp-annual-preflight.exe'
        if not exe.is_file():raise ValueError('Compilacion sin ejecutable')
        output.mkdir(parents=False,exist_ok=False)
        out=output/'wdp-annual-preflight-readonly.exe';shutil.copy2(exe,out)
        with out.open('rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest()
        (output/'readonly_manifest.json').write_text(json.dumps(dict(schema=1,scope='READ_ONLY_NO_TRIAL_FEATURES',sha256=h),indent=2),encoding='utf-8')
    return output

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    print('PREPARED_READ_ONLY_NOT_INSTALLED:',build_readonly(a.output))
if __name__=='__main__':main()
