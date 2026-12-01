"""Update the installed, verified 0.9.78 companion. No save/database writes."""
import argparse, csv, hashlib, json, os, shutil, subprocess, tempfile, datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parent
PAYLOAD=ROOT/'actualizacion'
DEFAULT=Path(r'C:\Program Files (x86)\Steam\steamapps\common\Football Manager 27')
BASE={'menu_bridge.py':'dda011f3b7ba788162efbe85e3e4c3df99ea06ca8d5ec98cd64e6b01d9c2fbbf','wdp_read_guard_0978.py':'461e947573092325f7e0a673c6f355783d7d2a862db4a41386be756175ce9357','wdp_menu_adapter.py':'0ee9d6feff31a55c23c6b419f37e7a50b32014f1be073aa9896c9c1478ad8c46','registro.py':'c3c9c92e3a0cf304b2702e31d6af51554a2cc5995f3e3d4bf3a27c23ab6f9b1f','registro_anual.py':'2c856de9a29e4837b109b2623c80b1a89e2c383f1e04f8319d3c5852b17d486f','identificar_guardado.py':'fc09e3f4d5e6c5c625e776df2c238e9785852b95cea6f77e81aeea428be9582e','cierre_competiciones.py':'6477d0e7d245f553a078df770509c5f763701aa53f63eb25cee6c9ca3c4b0eeb','fmlibre-probe.exe':'e43159f56e2a69dbf60dc046f82be4bf71068738a170a26f9e957ed59ee4d26c'}
BASE.update({'automatizacion.py': '6437ae33e68a2826bfeee81c5d7dd8af3250773e1243b818951242721937bdec', 'menu_core.py': 'df47527c8186150162dfe11036b885f15eecbe1219a5f8c6b9a730e70cd289fa', 'coordinador_temporada.py': '433b76420503e3892282d89b9d6760cf11d688ad979131c506ee2ce3f10c7779', 'contrastar_previa.py': '81351125a6b13a5f71230635beda1b4677621561df0ff01228d62ae2de80133b', 'lectura_guardado.py': '72454074460411dc018b33e9cc8772bcfd9af7b9df9e8103edc3c45157307790', 'puente_temporada.py': '2d1295a955da3c9369fa2f1aa454aff73c553f1d0c6273a9f87d74d796d267bf'})
BASE.update({'wdp0969_engine/MOTOR_SHA256.txt': 'e46f4095c7c32516c60c06f7dac2c4308a950fc1093f24cb7c6ff30ce5159142', 'wdp0969_engine/alcance_configurable.py': 'a05e68d3de34b5e602f8f73c3ebeaea2ea27f572daf38e2a832c7c07fec03d9e', 'wdp0969_engine/auditar_avanzado.py': '1fab03caf8926e30cd4d1db081915c0a02ef87f4c6c0b71423e0a160c4317fb2', 'wdp0969_engine/calibrar.py': '0b9cec740f1bf2aaf341582a4dd05123fc03fa9ae200863a4d96360c29805ba8', 'wdp0969_engine/cobertura_mundial.py': '75cf5e8bb905c59534ec7daee62a07e783e36783e004c9e80dd1c961a0cf7594', 'wdp0969_engine/comparar.py': '3979b459510141e18becc1bc07b699d15df696df41fbb8d08d1933e1839b1610', 'wdp0969_engine/contexto_club.py': '4619ba79ffdc066cc56e7d020f1b4bee2a996c754ae56ae414053c304d9653a4', 'wdp0969_engine/contrastar_historial.py': '8228f06d05bdd04a9088c0510c3c0365a0fda8459ac5699a64551443caaf2918', 'wdp0969_engine/diagnosticar_archivos.py': '97db2018c037fb2128e427bcbfa0925a9c7bf7303dc1113a9ee297e5a4a6b7e8', 'wdp0969_engine/equilibrio_anual.py': 'd27a9783cf8ddc7c1f949cf0123bbaa504154164bf8180cb17889337a7db6689', 'wdp0969_engine/evaluar_jugables.py': 'f561aa5cacf464a0ce4c41c033e43c3d92782ae4c64f800f3014afa871592578', 'wdp0969_engine/extraer_temporada.py': 'dac405df422a051d95f7993f737e2214a19855928b2ef3a874996bfb5a1c6535', 'wdp0969_engine/integrado_0969.py': 'c44a755597e378f67c566c202de4eee6ad4a59703f0999a1e59245a7184122b5', 'wdp0969_engine/inteligencia_desarrollo.py': 'ade4dde8fd281910859fa9274ec23e0ce7bca608794084c0a55508e3c7397930', 'wdp0969_engine/inteligencia_historica.py': '42151edc99daa53d8e8a76eb9868a4ad2eecca37dadf6c638c73048a02867922', 'wdp0969_engine/inteligencia_medica.py': '4a199a73d2b81857d316a8a10635f4dba4c8c99a1eb7cbeddf952a5a629b4d30', 'wdp0969_engine/ligas_jugables.py': '959f3fbf70967346f4125e707bcf5edd042d3f6db1d1f318e2de46744a26b4dc', 'wdp0969_engine/motor_avanzado.py': '635d7b9663de883f7c2ac1ac0b267cd31dd4aa53b93b8b7572ea14d9937276be', 'wdp0969_engine/motor_comparativo.py': 'c7742066ca9a2986dbc4e21b73cae10ae3ffec02ddaf9ffee7f310f81629975d', 'wdp0969_engine/motor_equilibrio.py': 'f01de06a2ca13e80198c6782f4af21838f404ec4df74d818d1c573cfd784b603', 'wdp0969_engine/motor_inteligencia.py': '8bcb6c0508e0db3fe7aeb8c34c84c441a9bb33c2e66bce81d04d4ac168e30bb2', 'wdp0969_engine/movilidad_cantera.py': '8f1a41b3c2c9594056ffbfa72f21049d6bc2859a01f58bf71dd90a6a951cc140', 'wdp0969_engine/previsualizar_integrado.py': 'e6bee98be27e85e55dfbf617cf106e8d35d43190292513cb03ab11c02b283104', 'wdp0969_engine/recuperar_jugables.py': '2230dde354076d5301f84948bc4fcccce058c72ef7433340b294ee93c0600905', 'wdp0969_engine/validar_historico.py': 'c5bfd9b334214d94ef5da6b2195d71b28535e496ad877b4ccbccf2427cf6faa7'})
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def require(ok,msg):
    if not ok:raise ValueError(msg)
def closed():
    require(os.name=='nt','Solo Windows')
    r=subprocess.run(['tasklist','/FI','IMAGENAME eq fm.exe','/FO','CSV','/NH'],capture_output=True,text=True,check=True,timeout=15)
    require(not any(row and row[0].lower()=='fm.exe' for row in csv.reader(r.stdout.splitlines())),'Cierra FM27 sin guardar antes de actualizar')
def atomic(src,dst):
    with tempfile.NamedTemporaryFile(dir=dst.parent,delete=False) as f:tmp=Path(f.name);f.write(src.read_bytes())
    try:os.replace(tmp,dst)
    finally:tmp.unlink(missing_ok=True)
def payload():
    m=json.loads((ROOT/'MANIFEST.json').read_text());files={p.relative_to(PAYLOAD).as_posix():sha(p) for p in PAYLOAD.rglob('*') if p.is_file() and '__pycache__' not in p.parts}
    require(m==files,'Paquete alterado');return m
def install(game,restore=False):
    f=game/'BepInEx'/'plugins'/'FM27WDPMenu'; b=game/'BepInEx'/'WDP-backups'/'bridge-0982-original.py';m=payload()
    require((game/'fm.exe').is_file() and (f/'FM27WDPMenu.dll').is_file() and (f/'version.txt').read_text().splitlines()[0]=='0.9.49','Se requiere menu estable 0.9.49 con 0.9.78')
    for n,h in BASE.items():
        if n!='menu_bridge.py':require(sha(f/n)==h,'Componente instalado distinto: '+n)
    bridge=f/'menu_bridge.py';old=BASE[bridge.name];new=m[bridge.name];current=sha(bridge)
    if restore:
        require(current==new and b.is_file() and sha(b)==old,'No se puede restaurar con seguridad');atomic(b,bridge);print('Puente 0.9.78 restaurado; auxiliares y respaldo conservados');return
    require(current in (old,new),'Puente desconocido; no se modifica')
    for n,h in m.items():
        p=f/n
        if n!=bridge.name and p.exists():require(sha(p)==h,'Archivo auxiliar distinto: '+n)
    if b.exists():require(sha(b)==old,'Respaldo distinto')
    if current==new:
        require(b.is_file() and all((f/n).is_file() and sha(f/n)==h for n,h in m.items()),'Instalacion incompleta; revisar');print('Ya instalado');return
    b.parent.mkdir(parents=True,exist_ok=True)
    if not b.exists():
        with b.open('xb') as out:out.write(bridge.read_bytes())
    added=[]
    try:
        for n in m:
            if n==bridge.name:continue
            p=f/n
            if not p.exists():
                p.parent.mkdir(parents=True,exist_ok=True);atomic(PAYLOAD/n,p);added.append(p)
        atomic(PAYLOAD/bridge.name,bridge)
    except BaseException:
        if sha(bridge)!=old:atomic(b,bridge)
        for p in added:p.unlink(missing_ok=True)
        raise
    print('WDP 0.9.82 instalado en modo solo lectura. DLL, lector, bases y guardados intactos.')
def main():
    a=argparse.ArgumentParser();a.add_argument('--game',type=Path);a.add_argument('--restore',action='store_true');x=a.parse_args();closed();g=x.game or DEFAULT
    if not (g/'fm.exe').is_file():g=Path(input('Ruta de FM27: ').strip().strip('"'))
    install(g,x.restore)
if __name__=='__main__':main()
