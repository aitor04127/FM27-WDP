"""CLI for read-only save/load diagnostics. Never authorizes writes."""
import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/'codigo/menu_0982'))
from eventos_guardado import analyze,name_hash,FLAGS,EXTENSION_HASH

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('log',type=Path);p.add_argument('--first',default='WDP_MODO_A.fm');p.add_argument('--copy',default='WDP_DIAG_EVENTOS_A.fm');p.add_argument('--second',default='WDP_MODO_B.fm');a=p.parse_args()
    rows=[json.loads(line) for line in a.log.read_text(encoding='utf-8-sig').splitlines() if line.strip()]
    print(json.dumps(analyze(rows,[('LOAD',a.first),('SAVE',a.copy),('LOAD',a.second)]),indent=2))
if __name__=='__main__':main()
