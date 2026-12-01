"""Read-only direct field preflight for the integrated Girona preview. Never writes FM."""
import argparse, datetime as dt, hashlib, json, subprocess, sys, tempfile
from pathlib import Path
from comparar import SAVES
from extraer_temporada import sha
from motor_equilibrio import stats

BUILD='size of image 0x1849a000, link timestamp 0x6aff57a2'
PROBE_HASH='e43159f56e2a69dbf60dc046f82be4bf71068738a170a26f9e957ed59ee4d26c'
FLAGS=('write_authorized','native_save_identity_verified','season_closure_verified')
DEFAULT=Path(r'C:\Program Files (x86)\Steam\steamapps\common\Football Manager 27')

def require(ok,msg):
    if not ok: raise ValueError(msg)

def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()).hexdigest()
def closed(x):return all(x.get(k) is False for k in FLAGS)
def snapshot_index(s):
    require(s.get('schema')==1 and s.get('build')==BUILD and type(s.get('saves_loaded')) is int and s['saves_loaded']>0,'Snapshot nativo incompatible')
    out={}
    for p in s['players']:
        u,c,a=p['uid'],p['currentAbility'],p['potentialAbility']
        require(type(u) is int and 0<u<=4294967295 and u not in out and type(c) is int and type(a) is int and 1<=c<=a<=200,'Poblacion invalida o UID duplicado')
        out[u]=p
    require(bool(out),'Poblacion vacia')
    return out

def birth(p):
    d=p['dateOfBirth'];return dt.date(d['year'],d['month'],d['day']).isoformat()

def plan(result,state,snap):
    require(result.get('schema')==1 and result.get('version')=='0.9.69' and result.get('mode')=='exact_girona_experimental' and closed(result),'Motor o flags incompatibles')
    e=result['extraction'];a=result['annual'];rows=a['rows'];scope=result['scope'];ev=state['evaluation']
    require(closed(e) and closed(state) and closed(ev) and state.get('ui_authorized') is False and a.get('write_authorized') is False,'Flags de seguridad invalidos')
    require(state['status']=='KNOWN_STATE_READ_ONLY' and state['local_enabled'] is True and ev['status']=='PREVIEW_CACHED' and ev['motor']=='0.9.69' and ev['mode']==result['mode'],'Menu sin previa vigente')
    require((e['baseline'],e['checkpoint'],e['end'],e['players'])==(SAVES[0][1],SAVES[2][1],SAVES[2][2],SAVES[2][3]),'Referencia inesperada')
    require((state['checkpoint'],state['date'],state['count'],state['loads'])==(e['checkpoint'],int(e['end'].replace('-','')),e['players'],snap['saves_loaded']),'Estado de menu diferente')
    by=snapshot_index(snap);require(snap['game_date']==state['date'] and len(by)==state['count'],'Poblacion o fecha no coincidente')
    seen=set();changes=[];held=[];bycomp={}
    for r in rows:
        u,c,p,n,d=(r[k] for k in ('uid','ca_before','pa_before','new_pa','delta_pa'))
        require(type(u) is int and u in by and u not in seen,'UID candidato duplicado o ausente');seen.add(u)
        require(all(type(v) is int for v in (c,p,n,d)) and 1<=c<=p<=200 and c<=n<=200 and n-p==d and -6<=d<=(1 if p>=190 else 3 if p>=180 else 8),'Delta PA invalido')
        require(r['new_ca']==c and r['delta_ca']==0 and r['write_authorized'] is False and str(r['competition']) in scope and r['season_start']==2027,'Candidato fuera de alcance')
        q=by[u];require((birth(q),q['currentAbility'],q['potentialAbility'])==(r['birth'],c,p),'Identidad/CA/PA discrepante: '+str(u))
        if not d:continue
        k=str(r['competition']);b=bycomp.setdefault(k,dict(closure_evidence=scope[k]['status'],source_counts={},targets=0,native_preflight_targets=0));b['targets']+=1
        source=r.get('source','unknown');b['source_counts'][source]=b['source_counts'].get(source,0)+1
        # Original native reversible schema only accepts -5..20. Do not silently clamp.
        if d < -5:held.append(u);continue
        b['native_preflight_targets']+=1
        changes.append(dict(uid=u,birth=int(r['birth'].replace('-','')),ca=c,pa=p,new_ca=c,new_pa=n))
    require(len(rows)==ev['evaluated']==ev['crosschecked']==a['summary']['evaluated'] and stats(rows)==ev['metrics'] and stats(rows)['delta_pa']==a['summary']['delta_pa'],'Resumen no coincide con menu')
    require(0<len(changes)<=256,'Numero de objetivos fuera del protocolo nativo')
    payload=dict(schema=1,scope='REVERSIBLE_TEST_ONLY',write_authorized=False,native_save_identity_verified=False,season_closure_verified=False,build=BUILD,date=snap['game_date'],loads=snap['saves_loaded'],baseline=sorted(by.values(),key=lambda x:x['uid']),changes=sorted(changes,key=lambda x:x['uid']))
    payload['plan_sha']=digest(payload)
    summary=dict(evaluated=len(rows),targets=len(changes)+len(held),native_targets=len(changes),held_native_delta_limit=held,by_competition=bycomp,metrics=stats(rows),plan_sha=payload['plan_sha'])
    return payload,summary

def check_journal(journal,manifest):
    lines=journal.read_text(encoding='utf-8-sig').splitlines();require(len(lines)==1,'Registro nativo inesperado')
    r=json.loads(lines[0]);require(r.get('status')=='PREFLIGHT_MATCH' and type(r.get('writes')) is int and r['writes']==0 and r.get('players')==len(manifest['baseline']) and r.get('targets')==len(manifest['changes']) and r.get('plan_sha')==manifest['plan_sha'] and all(r.get(k) is False for k in ('native_save_identity_verified','season_closure_verified','permanent_write_authorized')),'Preflight nativo no confirmado')
    return r

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--game',type=Path);args=p.parse_args()
    out=Path(__file__).resolve().parent/('preflight_0970_'+dt.datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json')
    report=dict(schema=1,tool='WDP 0.9.70 preflight',status='BLOCKED',write_authorized=False,native_save_identity_verified=False,season_closure_verified=False,game_writes=0)
    try:
        game=args.game or DEFAULT
        if not (game/'fm.exe').is_file():game=Path(input('Ruta de instalacion FM27 (sin comillas): ').strip().strip('"'))
        folder=game/'BepInEx'/'plugins'/'FM27WDPMenu';cfg=read(folder/'menu_config.json');exe=Path(cfg['probe']).resolve();saves=Path(cfg['saves'])
        require(exe.name.lower()=='fmlibre-probe.exe' and exe.is_file() and sha(exe)==PROBE_HASH,'Se exige el lector instalado SOLO LECTURA de 0.9.49')
        sys.path.append(str(folder))
        from menu_core import challenge_valid,session,single_game,now
        from automatizacion import probe
        from integrado_0969 import evaluate_pair
        from registro import snapshot_state
        state=read(folder/'menu_estado.json');initial=read(folder/'menu_sesion.json');pid=initial['pid']
        def guard():
            c=read(folder/'menu_sesion.json');require(challenge_valid(c,now()) and session(c)==session(initial) and single_game(pid),'Sesion modificada o no disponible')
            require(not (folder/'menu_preferencia.json').exists(),'Preferencia pendiente')
        require(all(state.get(k)==initial.get(k) for k in ('pid','nonce','loads')),'Menu de otra sesion');guard()
        require(state.get('status')=='KNOWN_STATE_READ_ONLY' and state.get('evaluation',{}).get('motor')=='0.9.69' and state['evaluation'].get('status')=='PREVIEW_CACHED' and closed(state),'Se requiere la previa visible en Temporada, no un estado transitorio')
        base,current=[saves/SAVES[i][0] for i in (0,2)]
        def files_ok():require(sha(base)==SAVES[0][1] and sha(current)==SAVES[2][1] and sha(exe)==PROBE_HASH,'Guardado o lector modificado')
        files_ok();print('Recalculando la previa 0.9.69 (solo lectura)...',flush=True)
        result=evaluate_pair(base,current);guard();files_ok()
        print('Contrastando los valores directos del juego...',flush=True)
        first=probe(exe,pid);guard();snapshot_state(first)
        manifest,summary=plan(result,state,first);report['proposal']=summary
        with tempfile.TemporaryDirectory(prefix='wdp0970_') as tmp:
            mp=Path(tmp)/'manifest.json';journal=Path(tmp)/'native.jsonl'
            mp.write_text(json.dumps(manifest,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
            guard();files_ok()
            r=subprocess.run([str(exe),'--pid',str(pid),'wdp-preflight','--input',str(mp),'--journal',str(journal)],capture_output=True,encoding='utf-8',errors='replace',timeout=300,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            report['probe_exit']=r.returncode;report['probe_output']=(r.stdout+'\n'+r.stderr)[-1500:]
            require(r.returncode==0 and journal.is_file(),'Comando nativo preflight no disponible o fallo')
            report['native']=check_journal(journal,manifest)
        guard();last=probe(exe,pid);guard();files_ok()
        require(snapshot_state(first)==snapshot_state(last) and first['saves_loaded']==last['saves_loaded'] and snapshot_index(first)==snapshot_index(last),'Poblacion modificada durante preflight')
        report.update(status='DIRECT_FIELDS_MATCH_READ_ONLY',population_stable=True,checkpoint=state['checkpoint'],career=state['career'],date=state['date'],limits=['Poblacion coincidente no demuestra identidad nativa de guardado.','Cierre oficial no verificado; archivo e historial experimentales.','No prueba escritura ni persistencia. No autorizacion.'])
    except Exception as exc:report['error']=str(exc)[:1000]
    with out.open('x',encoding='utf-8') as f:json.dump(report,f,ensure_ascii=False,indent=2,allow_nan=False)
    print(report['status'],'\nInforme:',out,flush=True)
    return 0 if report['status']=='DIRECT_FIELDS_MATCH_READ_ONLY' else 1
if __name__=='__main__':raise SystemExit(main())
