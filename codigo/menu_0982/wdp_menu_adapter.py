"""Read-only WDP 0.9.69 bridge, intentionally separate from stable Python imports."""
import json, sys, subprocess, tempfile, hashlib, os, uuid
from pathlib import Path
from coordinador_temporada import choose_baseline, registered_path, check_hash
from registro import ancestors
from contrastar_previa import contrast
from motor_equilibrio import stats

BASE='90ba374e90967833f927f1aaaa6ef84b1f67c250e2270cf7563d087ca9d106f6'
CURRENT='0680bef63fb5ddf37a26504c130d0f52e1aa8811623fce4a2897f95d1c3a9af6'
FLAGS=('write_authorized','native_save_identity_verified','season_closure_verified')

def blocked(status):return dict(status=status,write_authorized=False)

def validate(result, state, baseline, snapshot):
    if result.get('version')!='0.9.69' or result.get('schema')!=1 or any(result.get(k) is not False for k in FLAGS):raise ValueError('Resultado inseguro')
    e=result['extraction'];a=result['annual'];rows=a['rows'];scope=result['scope']
    if (e['baseline'],e['checkpoint'],int(e['end'].replace('-','')),e['players'])!=(baseline,state['checkpoint'],state['date'],state['count']):raise ValueError('Resultado de otro guardado')
    if any(e.get(k) is not False for k in FLAGS) or a.get('write_authorized') is not False:raise ValueError('Previa insegura')
    if len({r['uid'] for r in rows})!=len(rows):raise ValueError('UID duplicado')
    for r in rows:
        ca,pa,new,d=r['ca_before'],r['pa_before'],r['new_pa'],r['delta_pa']
        if not all(type(v) is int for v in (ca,pa,new,d)) or not 1<=ca<=pa<=200 or not ca<=new<=200 or new-pa!=d or not -6<=d<=(1 if pa>=190 else 3 if pa>=180 else 8) or r['new_ca']!=ca or r['delta_ca']!=0 or str(r['competition']) not in scope or r.get('write_authorized') is not False:raise ValueError('Propuesta invalida')
    if stats(rows)['delta_pa']!=a['summary']['delta_pa'] or a['summary']['evaluated']!=len(rows):raise ValueError('Resumen incoherente')
    native=contrast(dict(rows=[dict(uid=r['uid'],birth=r['birth'],ca=r['ca_before'],pa=r['pa_before']) for r in rows],inactivity_candidates=[]),e,snapshot)
    if native['status']!='CANDIDATES_MATCH':raise ValueError('Candidatos no coinciden con la lectura nativa')
    projection=dict(status='PREVIEW_CACHED',evaluated=len(rows),metrics=stats(rows),motor='0.9.69',mode=result['mode'],crosschecked=native['matched'],write_authorized=False,season_closure_verified=False,native_save_identity_verified=False)
    cov=result.get('scope_coverage')
    if cov is not None:
        if not isinstance(cov,dict) or cov.get('status') not in ('SCOPE_PARTIAL_OR_UNAVAILABLE','SCOPE_CANDIDATES_COVER_CONFIRMED_PROFILE') or any(cov.get(k) is not False for k in ('division_scope_verified','rolling_period_verified','write_authorized')) or any(type(cov.get(k)) is not int or cov[k]<0 for k in ('selected','available','held')) or cov['selected']!=cov['available']+cov['held']:
            raise ValueError('Cobertura de alcance incoherente')
        projection['scope_coverage']=cov
    return projection

def profile_for(career,root,profile_dir=None):
    if not isinstance(career,str) or str(uuid.UUID(career))!=career:raise ValueError('UUID de carrera invalido')
    name='alcance_perfil_'+career+'.json'
    paths=([profile_dir/name] if profile_dir is not None else [])+[root/name]
    return next((p for p in paths if p.is_file()),None)

class Worker:
    def __init__(self,root,*,profile_dir=None,config_root=None):
        self.root=root;self.config_root=config_root or root;self.profile_dir=profile_dir;self.cached=None;self.preflight_inputs=None
    def __call__(self,reg,folder,watcher,read,state):
        self.preflight_inputs=None
        files=watcher.scan(reg,folder);h=state['checkpoint'];current=registered_path(files,h);profile=False
        if current is None:return blocked('WAITING_REGISTERED_FILE')
        if h==CURRENT:
            chain=ancestors(reg,h)
            b=next((x for x in chain[1:] if x['sha']==BASE and x['career']==state['career']),None)
            baseline=registered_path(files,BASE)
            if b is None or baseline is None:return blocked('WAITING_EXACT_BASELINE')
            base=BASE;selection=None;selection_hash=None
        else:
            chosen=choose_baseline(reg,dict(state,count=state['count']),files,annual=True)
            if chosen is None:return blocked('WAITING_REGISTERED_BASELINE')
            base,baseline=chosen
            try:
                selection=profile_for(state.get('career'),self.config_root,self.profile_dir)
            except (TypeError,ValueError,AttributeError):return blocked('WAITING_MANUAL_SCOPE')
            profile=selection is not None
            if not profile:
                pair=self.config_root/'alcance_confirmado.json'
                try:
                    e=json.loads(pair.read_text(encoding='utf-8-sig'))['extraction']
                    if (e['baseline'],e['checkpoint'])==(base,h):selection=pair
                except (OSError,ValueError,KeyError,TypeError):pass
            if selection is None:
                pending = blocked('WAITING_MANUAL_SCOPE')
                try:
                    from alcance_resumen import read_summary
                    pending['league_settings'] = read_summary(current)
                    from alcance_seleccionado import selected_male_settings, POLICY
                    pending['scope_policy'] = POLICY
                    pending['selected_male_settings'] = selected_male_settings(pending['league_settings'])
                except (ImportError, OSError, ValueError, RuntimeError) as error:
                    pending['league_settings_error'] = str(error)
                return pending
            selection_hash=hashlib.sha256(selection.read_bytes()).hexdigest()
            try:
                s=json.loads(selection.read_text(encoding='utf-8-sig'))
                if profile:
                    if s.get('career')!=state['career'] or s.get('write_authorized') is not False or s.get('policy')!='CONFIRMED_SELECTED_MALE_DIVISIONS':return blocked('WAITING_MANUAL_SCOPE')
                else:
                    e=s['extraction']
                    if (e['baseline'],e['checkpoint'])!=(base,h) or s.get('write_authorized') is not False:return blocked('WAITING_MANUAL_SCOPE')
            except (OSError,ValueError,KeyError,TypeError):return blocked('WAITING_MANUAL_SCOPE')
        check_hash(baseline,base);check_hash(current,h);key=(base,h,selection_hash,profile)
        if self.cached is None or self.cached[0]!=key:
            with tempfile.TemporaryDirectory() as tmp:
                out=Path(tmp)/'result.json';cmd=[sys.executable,str(self.root/'integrado_0969.py'),str(baseline),str(current),str(out)]
                if profile:cmd+=['--scope-profile',str(selection),'--career',state['career']]
                elif selection:cmd+=['--selection-report',str(selection)]
                proc=subprocess.run(cmd,capture_output=True,timeout=600,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                if proc.returncode or not out.is_file():
                    detail = proc.stderr.decode('utf-8', errors='replace').strip()
                    raise ValueError(f'Motor integrado (exit={proc.returncode}, resultado={out.is_file()}): {detail}')
                result=json.loads(out.read_text(encoding='utf-8'))
        else:result=self.cached[1]
        snapshot=read();projection=validate(result,state,base,snapshot)
        check_hash(baseline,base);check_hash(current,h)
        if selection and hashlib.sha256(selection.read_bytes()).hexdigest()!=selection_hash:raise ValueError('Alcance cambiado durante lectura')
        self.cached=(key,result)
        self.preflight_inputs=(snapshot,current,baseline)
        return projection
