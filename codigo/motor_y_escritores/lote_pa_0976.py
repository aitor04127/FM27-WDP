"""Disposable, active-statistics batch PA trial. No automatic application."""
import argparse, datetime as dt, json, os, shutil, subprocess, sys
from pathlib import Path
from preflight_0970 import DEFAULT, PROBE_HASH, SAVES, read, require, sha, plan, snapshot_index, digest, check_journal
from ensayo_pa_0973 import wait_ready, new_load, same_population, copy_exclusive, WRITER_HASH
from extraer_temporada import read_save, unique
from preparar_escritor_0971 import find_cargo
ROOT=Path(__file__).resolve().parent
ORIGINAL_SOURCES={'main.rs':'a49358e2ea003f2a15e069b5f3eda78d1be7fd88ce2192f3f44b47dc864ec512','wdp_generic.rs':'7f511b7090f9bd83274991e320045eb9e4aac36b9f556d0055ccd4732e5f9a9a'}
PATCH_SOURCES={'wdp_generic_0976.rs': 'ed979746157e3ff3d7b940b9c6bda114172758b337e374eea54227518bf3d3ee', 'main_0976.rs': 'f84650308b0f2545f8fa7d33ec8d7724f26f19bf23f96ba22a70f26a43123016'}

def compact(s):
    require(s.get('game_date')==20280621,'Fecha nativa distinta')
    by=snapshot_index(s);require(len(by)==64327,'Poblacion nativa distinta')
    return {u:(p.get('dateOfBirth'),p['currentAbility'],p['potentialAbility']) for u,p in by.items()}

def select_batch(full,result):
    rows={r['uid']:r for r in result['annual']['rows']}
    require(len(rows)==3567 and len(full['changes'])==208,'Previa distinta')
    active=[];held=[]
    for t in full['changes']:
        r=rows[t['uid']];scope=result['scope'][str(r['competition'])]
        if r.get('source')=='active' and scope['status']=='round_robin_and_table':active.append(t)
        else:held.append(t['uid'])
    require(len(active)==184 and len(held)==24,'Alcance de prueba distinto')
    m=dict(full,changes=active);m.pop('plan_sha',None);m['plan_sha']=digest(m)
    return m,held

def expected_after(before,changes):
    out=dict(before);seen=set()
    for t in changes:
        u=t['uid'];require(u in out and u not in seen,'Objetivo ausente o duplicado');seen.add(u)
        birth,c,p=out[u];require((birth['year']*10000+birth['month']*100+birth['day'],c,p)==(t['birth'],t['ca'],t['pa']),'Objetivo distinto')
        d=t['new_pa']-p;require(t['new_ca']==c and c<=t['new_pa']<=200 and -5<=d<=(1 if p>=190 else 3 if p>=180 else 8) and d!=0,'Delta invalido')
        out[u]=(birth,c,t['new_pa'])
    return out

def check_disk(a,b,changes):
    require(a['game_date']==b['game_date']=='2028-06-21' and a['build']==b['build'],'Fecha/build distinto')
    x,y=unique(a['players']),unique(b['players']);require(x.keys()==y.keys() and len(x)==63516,'Poblacion decodificada distinta')
    targets={t['uid']:t for t in changes};require(len(targets)==len(changes),'Objetivo duplicado')
    diffs={i for i in x if (x[i]['birth'],x[i]['ca'],x[i]['pa'])!=(y[i]['birth'],y[i]['ca'],y[i]['pa'])}
    require(diffs==targets.keys(),'Diferencias de disco inesperadas')
    for u,t in targets.items():
        require(int(x[u]['birth'].replace('-',''))==t['birth'] and (x[u]['ca'],x[u]['pa'],y[u]['birth'],y[u]['ca'],y[u]['pa'])==(t['ca'],t['pa'],x[u]['birth'],t['ca'],t['new_pa']),'Valores de disco distintos')
    return {'matched':len(x),'changed':len(diffs),'net_pa':sum(t['new_pa']-t['pa'] for t in changes),'warnings_before':a.get('warnings',{}),'warnings_after':b.get('warnings',{})}

def check_held(path,m):
    rs=[json.loads(line) for line in path.read_text(encoding='utf-8-sig').splitlines()];ts=m['changes'];n=len(ts)
    require(len(rs)==n+3,'Registro nativo incompleto')
    p,s,*middle,r=rs
    require(p.get('status')=='PREFLIGHT_MATCH' and p.get('plan_sha')==m['plan_sha'] and p.get('players')==64327 and p.get('targets')==n and p.get('writes')==0 and all(p.get(k) is False for k in ('native_save_identity_verified','season_closure_verified','permanent_write_authorized')),'Preflight distinto')
    require(s.get('status')=='PERSISTENCE_TRIAL_STARTED' and middle==[dict(status='INTENT',uid=t['uid'],field='pa',old=t['pa'],new=t['new_pa']) for t in ts],'Intenciones distintas')
    require(r==dict(status='PERSISTENCE_TRIAL_HELD_VERIFIED',writes=n,players=64327,permanent_write_authorized=False),'Retencion no verificada');return rs

def compile_trial(work):
    src=ROOT/'native_source';rel=Path('crates/fmlibre-probe/src');cargo=find_cargo();require(cargo,'Cargo no disponible')
    for name,h in ORIGINAL_SOURCES.items():require(sha(src/rel/name)==h,'Fuente 0971 distinta: '+name)
    for name,h in PATCH_SOURCES.items():require(sha(ROOT/name)==h,'Parche de fuente distinto: '+name)
    dst=work/'native_source';shutil.copytree(src,dst,ignore=shutil.ignore_patterns('target','.git'))
    for name in ORIGINAL_SOURCES:shutil.copyfile(ROOT/(Path(name).stem+'_0976.rs'),dst/rel/name)
    env=dict(os.environ,CARGO_TARGET_DIR=str(ROOT/'build_0976'));log=work/'compilacion.log'
    with log.open('x',encoding='utf-8') as f:
        for args in (['test','--locked','-p','fmlibre-probe','wdp_generic::tests::pa_only_gate','--','--exact'],['build','--locked','--release','-p','fmlibre-probe']):
            print('Cargo '+' '.join(args),flush=True);f.write('> cargo '+' '.join(args)+'\n');f.flush()
            r=subprocess.run([cargo,*args],cwd=dst,env=env,stdout=f,stderr=subprocess.STDOUT);f.flush();require(r.returncode==0,'Compilacion fallo: '+str(log))
            if args[0]=='test':
                t=log.read_text(encoding='utf-8',errors='replace');require('pa_only_gate ... ok' in t and '1 passed; 0 failed' in t,'Prueba nativa no confirmada')
    binary=ROOT/'build_0976'/'release'/'fmlibre-probe.exe';require(binary.is_file(),'No se genero escritor')
    writer=work/'wdp-persistencia-0976.exe';shutil.copyfile(binary,writer);return writer,sha(writer)

def main():
    # 0.9.81: completed historical trial; no new native writer invocation.
    from coordinador_0981 import stop_legacy_trial
    return stop_legacy_trial()

if __name__=='__main__':raise SystemExit(main())
