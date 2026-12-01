"""Read-only connection of the existing career history and the validated engine.
No writes to game, no preview reservations, no import of disposable history.
"""
from collections import Counter, defaultdict
from pathlib import Path
import datetime as dt
import sys
from registro import ancestors, sha_file
from registro_anual import history_year
from registro_0980 import load_evidence, ORIGINAL, RESULT, SCOPE
from wdp_menu_adapter import Worker
from fecha_anual import assess_date
from estado_ciclo_copia import inspect_cycle

ROOT=Path(__file__).resolve().parent
FLAGS=dict(write_authorized=False,native_save_identity_verified=False,season_closure_verified=False,permanent_write_authorized=False,automatic_playable_detection=False)

def assess(reg,state,result,trial):
    if state.get('status')!='KNOWN_STATE_READ_ONLY' or state.get('local_enabled') is not True:raise ValueError('Estado no vigente')
    if any(state.get(k) is not False for k in ('write_authorized','native_save_identity_verified','season_closure_verified')):raise ValueError('Estado inseguro')
    chain=ancestors(reg,state['checkpoint']); head=chain[0];cid=state['career']; ids={x['sha'] for x in chain}
    if any(x['career']!=cid for x in chain) or (head['date'],head['count'])!=(state['date'],state['count']):raise ValueError('Cadena de carrera incompatible')
    if result['extraction']['checkpoint']!=head['sha'] or result['extraction']['baseline'] not in ids:raise ValueError('Base fuera de la cadena')
    if any(result.get(k) is not False for k in ('write_authorized','native_save_identity_verified','season_closure_verified','automatic_playable_detection')):raise ValueError('Resultado inseguro')
    hist=defaultdict(list)
    for r in reg.execute('SELECT h.* FROM history h JOIN checkpoint c ON c.sha=h.checkpoint WHERE c.career=?',(cid,)):
        hist[(history_year(r['season']),r['uid'])].append((r['birth'],r['checkpoint']))
    trial_index={t['uid']:t for t in trial['targets']}
    changes=[r for r in result['annual']['rows'] if r['delta_pa']]; counts=Counter(); sources=Counter(); historical=Counter(); seen=set(); sample=[]; experimental=0
    for r in changes:
        u,y=r['uid'],r['season_start']; b=int(dt.date.fromisoformat(r['birth']).strftime('%Y%m%d')); comp=result['scope'][str(r['competition'])]
        if u in seen or type(y) is not int or y!=comp.get('season_start',2027 if result.get('mode')=='exact_girona_experimental' and head['sha']==ORIGINAL else None) or not 1900<=y<=state['date']//10000:raise ValueError('Identidad anual incompatible')
        seen.add(u)
        reasons=[]; prev=hist.get((y,u),[])
        if prev:
            hstatus='UID_BIRTH_CONFLICT' if any(x[0]!=b for x in prev) else 'LEGACY_HISTORY_ON_CHAIN' if any(x[1] in ids for x in prev) else 'LEGACY_HISTORY_OTHER_BRANCH'
            historical[hstatus]+=1;reasons.append(hstatus)
        evidence=comp['status'];source=r.get('source','unknown');sources[source]+=1
        if source!='active':reasons.append('NON_ACTIVE_STATISTICS')
        if evidence not in ('round_robin_and_table','annual_membership_candidate'):reasons.append('INSUFFICIENT_REGULAR_TABLE_EVIDENCE')
        if not -5<=r['delta_pa']<=8:reasons.append('NATIVE_TRIAL_DELTA_LIMIT')
        # The disposable batch is NOT an applied event in the real career registry.
        t=trial_index.get(u)
        if head['sha']==ORIGINAL and y==trial['season'] and t and (t['birth'],t['ca'],t['pa'],t['new_pa'])==(b,r['ca_before'],r['pa_before'],r['new_pa']):
            experimental+=1;reasons.append('HISTORICAL_DISPOSABLE_TRIAL_MATCH')
        counts.update(set(reasons) or ['NO_ADDITIONAL_LOCAL_BLOCK'])
        if len(sample)<12:sample.append(dict(uid=u,season=y,competition=r['competition'],reasons=reasons))
    return dict(schema=1,version='0.9.82',status='BLOCKED_PRODUCTION_READ_ONLY',checkpoint=head['sha'],career=cid,proposal_count=len(changes),legacy_history_matches=dict(historical),source_counts=dict(sources),local_review_counts=dict(counts),historical_trial_scope=SCOPE,exact_disposable_trial_matches=experimental,disposable_result_known=head['sha']==RESULT,season_evidence={k:dict(status=v['status'],season_start=v.get('season_start',2027 if result.get('mode')=='exact_girona_experimental' and head['sha']==ORIGINAL else None)) for k,v in result['scope'].items()},sample=sample,production_eligible=0,**FLAGS)

class UnifiedWorker(Worker):
    def __init__(self,root,*,profile_dir=None,config_root=None,copy_ledger=None,native_runner=None):
        super().__init__(root,profile_dir=profile_dir,config_root=config_root); self.trial=None; self.annual_plan=None
        self.copy_ledger=copy_ledger; self.native_runner=native_runner
    def __call__(self,reg,folder,watcher,read,state):
        self.annual_plan=None
        schedule=assess_date(reg,state,self.config_root/'fecha_anual.json')
        if schedule['status']!='DATE_REACHED_READ_ONLY':
            self.preflight_inputs=None
            return dict(status=schedule['status'],annual_schedule=schedule,**FLAGS)
        cycle=inspect_cycle(self.copy_ledger,reg,state,schedule)
        if cycle['status'].startswith('BLOCKED_'):
            self.preflight_inputs=None
            return dict(status=cycle['status'],annual_schedule=schedule,copy_cycle=cycle,**FLAGS)
        projection=super().__call__(reg,folder,watcher,read,state)
        projection['annual_schedule']=schedule
        projection['copy_cycle']=cycle
        if projection['status']!='PREVIEW_CACHED':return projection
        try:
            if self.trial is None:self.trial=load_evidence(ROOT/'evidencia_0982'/'escritura.json',ROOT/'evidencia_0982'/'recarga.json')[0]
            projection['safety_0982']=assess(reg,state,self.cached[1],self.trial)
        except Exception as e:
            projection['safety_0982']=dict(schema=1,version='0.9.82',status='BLOCKED_SAFETY_ERROR',error=str(e)[:300],production_eligible=0,**FLAGS)
        # Only a fresh preview and due cycle may prepare a diagnostic native plan.
        if self.preflight_inputs is not None and projection['annual_schedule']['status']=='DATE_REACHED_READ_ONLY':
            try:
                from puente_preflight_anual import prepare
                engine=self.root
                if str(engine) not in sys.path:sys.path.append(str(engine))
                from contrato_nativo_anual import compact_plan
                first,current,baseline=self.preflight_inputs
                report=prepare(reg,state,first,read(),self.cached[1],self.config_root/'fecha_anual.json',current,baseline,make_plan=compact_plan)
                self.annual_plan=report['plan']
                # Do not publish the full player population in menu_estado.json.
                projection['annual_preflight']={k:v for k,v in report.items() if k!='plan'}
                if self.annual_plan:
                    projection['annual_preflight']['plan_sha']=self.annual_plan['plan_sha']
                    if self.native_runner is not None:
                        projection['native_preflight']=self.native_runner(self.annual_plan,state,read)
                        if projection['native_preflight']['status']!='ANNUAL_LIVE_PREFLIGHT_MATCH':self.annual_plan=None
                    # The native read can take time. Recheck both save files and the scope source.
                    if sha_file(current)[0]!=state['checkpoint'] or sha_file(baseline)[0]!=report['baseline']:
                        raise ValueError('Guardados cambiados durante preflight')
                    if self.cached[0] is not None and self.cached[0][2] is not None:
                        from wdp_menu_adapter import profile_for
                        profile=profile_for(state['career'],self.config_root,self.profile_dir) if self.cached[0][3] else self.config_root/'alcance_confirmado.json'
                        if profile is None or sha_file(profile)[0]!=self.cached[0][2]:raise ValueError('Alcance cambiado durante preflight')
                    again=inspect_cycle(self.copy_ledger,reg,state,schedule)
                    if again!=cycle or assess_date(reg,state,self.config_root/'fecha_anual.json')!=schedule:
                        self.annual_plan=None
                        projection.pop('native_preflight',None)
                        projection['annual_preflight']=dict(status='BLOCKED_CYCLE_CHANGED',**FLAGS)
                        projection['copy_cycle']=again
            except Exception as e:
                self.annual_plan=None
                projection.pop('native_preflight',None)
                projection['annual_preflight']=dict(status='BLOCKED_PREFLIGHT_ERROR',error=str(e)[:300],**FLAGS)
        return projection
