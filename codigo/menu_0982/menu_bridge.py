"""0.9.49 single read-only companion: menu, history and season previews.
No native write command, no inferred career lineage, no trial-history import.
"""
import argparse, time, subprocess, json, os, copy, faulthandler
from pathlib import Path
from contextlib import closing,contextmanager,nullcontext
from menu_core import (now,read,challenge_valid,session,single_game,summarize,preference)
from automatizacion import atomic_json,closed_state,SaveWatcher,resolve,probe
from registro import connect
from history_export import publish_history
from coordinador_temporada import cache_open
from registro_anual import open_ledger
from identificar_guardado import make_guard
from puente_temporada import cycle,menu_projection
from eventos_guardado import read_candidate_hint,publishable_hint,same_observer_cursor,observer_cursor
from continuidad_observada import continuity_cursor_valid


def integrated_tick(reg,cache,ledger,folder,watcher,read_live,challenge,pid_check,references,publish,history_path,*,pending=lambda:False,clock=now,gate_factory=make_guard,extractor=None,advanced_worker=None,continuity=None,event_trace=None,diagnostic_gate=None,career_advisor=None,observation_recorder=None):
    ch=challenge()
    def fail(status,**extra):return closed_state(status,schema=1,**extra)
    if not challenge_valid(ch,clock()) or not pid_check(ch['pid']):
        if continuity is not None:continuity.reset()
        return fail('WAITING_SESSION')
    def checked_ch():
        c=challenge()
        if not challenge_valid(c,clock()) or session(c)!=session(ch) or not pid_check(ch['pid']):raise ValueError('Sesion cambiada')
        return c
    def guarded_read():
        if pending():raise ValueError('Preferencia pendiente')
        checked_ch();s=read_live();c=checked_ch()
        if s.get('saves_loaded')!=c['loads']:raise ValueError('Recarga durante lectura')
        return s
    gate=gate_factory(reg,folder)
    g=gate(guarded_read,None)
    if diagnostic_gate is not None:
        try:
            observed=checked_ch()
            if same_observer_cursor(ch,observed):diagnostic_gate(g,observed)
        except (ValueError,TypeError,KeyError,OSError):pass
    def record_identity(advice=None):
        # The optional observer is separate from preview/registration. Never
        # publish its receipt as authority or let a storage failure change the gate.
        if observation_recorder is None or career_advisor is None:return
        try:
            def check():
                observed=checked_ch()
                if pending() or not same_observer_cursor(ch,observed):raise ValueError('Observacion de sesion cambiada')
                return observed
            anchor=check()
            if not observation_recorder.wants(g,anchor):return
            if advice is None:advice=career_advisor.inspect(reg,folder,g,guarded_read)
            check()
            observation_recorder.record(reg,g,advice,anchor,check)
        except Exception as e:
            # A local diagnostic lock or storage error cannot affect gameplay.
            if hasattr(observation_recorder,'trace'):
                observation_recorder.trace('automatic_observation_error',error=type(e).__name__,detail=str(e)[:200])
    if g['status']!='REGISTERED_POPULATION_CANDIDATE':
        result=fail(g['status'],**{k:g[k] for k in ('error','uncertain','candidates','distinct_files','excluded') if k in g})
        if continuity is not None:
            if g['status']=='UNREGISTERED_POPULATION_CANDIDATE' and continuity.anchor is not None:
                try:
                    snap=guarded_read();observed=checked_ch()
                    if same_observer_cursor(ch,observed):
                        result['continuity']=continuity.propose(reg,g,snap,observed,clock(),event_trace=event_trace)
                    else:continuity.reset()
                except (ValueError,TypeError,KeyError,OSError):
                    continuity.reset()
            elif g['status']!='NO_SAVED_POPULATION_MATCH':continuity.reset()
        if event_trace is not None:
            try:
                observed=checked_ch()
                hint=read_candidate_hint(event_trace,g,observed,clock())
                after=checked_ch()
                if hint is not None and same_observer_cursor(ch,observed) and same_observer_cursor(observed,after):
                    if reg is not None:
                        from registro import event_registered_history
                        registered=event_registered_history(reg,g,hint)
                        if registered is not None:hint['registered_history_candidate']=registered
                    result['event_name_candidate']=hint
            except (OSError,ValueError,TypeError,KeyError,AttributeError):pass
        if career_advisor is not None and g['status'] in ('REGISTRY_CONFLICT','UNREGISTERED_POPULATION_CANDIDATE','AMBIGUOUS_SAVED_POPULATION'):
            try:
                from identidad_carrera import publishable_advice
                advice=career_advisor.inspect(reg,folder,g,guarded_read)
                observed=checked_ch()
                if same_observer_cursor(ch,observed):
                    advice.update(pid=observed['pid'],nonce=observed['nonce'],loads=observed['loads'],observed_utc=clock())
                    if 'observer_cursor' in observed:advice['observer_cursor']=copy.deepcopy(observed['observer_cursor'])
                    if publishable_advice(advice,g['status'],observed,clock()):
                        from fecha_anual import calendar_from_advice
                        calendar=calendar_from_advice(reg,advice,g['date'],history_path.parent/'fecha_anual.json')
                        if calendar is not None:advice['candidate_calendar']=calendar
                        result['career_identity_candidate']=advice
                        record_identity(advice)
            except (OSError,ValueError,TypeError,KeyError,AttributeError,subprocess.SubprocessError):pass
        return result
    record_identity()
    watcher.scan(reg,folder);a=guarded_read();b=guarded_read();files=watcher.scan(reg,folder)
    base=resolve(reg,a,b,files)
    if base['status']!='KNOWN_STATE_READ_ONLY':
        if continuity is not None:continuity.reset()
        return fail(base['status'])
    target=dict(checkpoint=base['checkpoint'],career=base['career'],date=base['date'],players=base['count'])
    if gate(guarded_read,target)['status']!='REGISTERED_POPULATION_CANDIDATE':
        if continuity is not None:continuity.reset()
        return fail('FILE_GATE_CHANGED')
    if continuity is not None:
        try:
            observed=checked_ch()
            if same_observer_cursor(ch,observed):continuity.observe(reg,g,b,observed,clock())
            else:continuity.reset()
        except (ValueError,TypeError,KeyError,OSError):continuity.reset()
    if career_advisor is not None:
        try:career_advisor.remember(reg,g,b)
        except (OSError,ValueError,TypeError,KeyError,AttributeError):pass
    state=summarize(reg,base,checked_ch(),clock())
    state=publish_history(reg,state,references,history_path)
    if pending():return state
    checked_ch();publish(state)
    if not state['local_enabled']:return state
    # Reuse the initial full scan only within this cycle; recheck all hashes and live state before reserve.
    def cycle_gate(reader,s):
        return g if s is None else gate(reader,s)
    if advanced_worker is None:
        worker=cycle(reg,cache,ledger,folder,watcher,guarded_read,checked_ch,pid_check,
                     clock=clock,file_guard=cycle_gate,**({'extractor':extractor} if extractor else {}))
    else:
        worker=advanced_worker(reg,folder,watcher,guarded_read,state)
    if pending():return state
    last=checked_ch()
    # Check again before publication, including preference. A proposal is not applied history.
    if gate(guarded_read,target)['status']!='REGISTERED_POPULATION_CANDIDATE':
        if continuity is not None:continuity.reset()
        return fail('FILE_GATE_CHANGED')
    base2=resolve(reg,guarded_read(),guarded_read(),watcher.scan(reg,folder))
    if base2.get('checkpoint')!=base['checkpoint'] or base2.get('career')!=base['career']:
        if continuity is not None:continuity.reset()
        return fail('STATE_CHANGED')
    final=summarize(reg,base2,checked_ch(),clock())
    if final.get('local_enabled') is not True: return publish_history(reg,final,references,history_path)
    final['evaluation']=menu_projection(final,worker,last,clock()) if advanced_worker is None else worker
    final['evaluation_diagnostic']=worker.get('status')
    return publish_history(reg,final,references,history_path)


@contextmanager
def exclusive_worker(path):
    # OS lock is released even when the Unity host kills its child.
    with path.open('a+b') as f:
        f.seek(0,2)
        if f.tell()==0:f.write(b'0');f.flush()
        f.seek(0)
        if os.name=='nt':
            import msvcrt
            msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        try:yield
        finally:
            f.seek(0)
            if os.name=='nt':msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
            else:fcntl.flock(f.fileno(),fcntl.LOCK_UN)


# The previous snapshot is display-only, never passed to the coordinator or preference.
DISPLAY_TTL=600
SAFE_FLAGS=('native_save_identity_verified','season_closure_verified','ui_authorized','write_authorized')
TRANSIENT=('CHECKING','WAITING_SESSION','WAITING_OR_READ_FAILED')

class StatePublisher:
    def __init__(self,write,clock=now):
        self.write=write;self.clock=clock;self.last=None;self.bound=None;self.last_output=None;self.challenge=None
    def bind(self,ch):
        key=session(ch)
        self.challenge=copy.deepcopy(ch)
        if key!=self.bound:self.last=None;self.bound=key
    def publish(self,s):
        value=copy.deepcopy(s)
        value.pop('last_read_only',None)
        status=value.get('status')
        advice=value.get('career_identity_candidate')
        if advice is not None:
            from identidad_carrera import publishable_advice
            if not publishable_advice(advice,status,self.challenge,self.clock()):value.pop('career_identity_candidate',None)
        event_hint=value.get('event_name_candidate')
        if event_hint is not None and not publishable_hint(event_hint,self.bound,self.clock(),status,self.challenge):value.pop('event_name_candidate',None)
        hint=value.get('continuity')
        if hint is not None and (status!='UNREGISTERED_POPULATION_CANDIDATE' or not isinstance(hint,dict) or hint.get('status')!='PARENT_CANDIDATE_USER_CONFIRMATION_REQUIRED' or self.bound!=tuple(hint.get(k) for k in ('pid','nonce','loads')) or type(hint.get('observed_utc')) is not int or not 0<=self.clock()-hint['observed_utc']<=180 or any(hint.get(k) is not False for k in ('write_authorized','registration_authorized','native_lineage_verified','native_save_identity_verified')) or not continuity_cursor_valid(hint,self.challenge or {},self.clock())):
            value.pop('continuity',None)
        if status=='KNOWN_STATE_READ_ONLY':
            if self.bound is None or tuple(value.get(k) for k in ('pid','nonce','loads'))!=self.bound or any(value.get(k) is not False for k in SAFE_FLAGS) or type(value.get('observed_utc')) is not int or not 0<=self.clock()-value['observed_utc']<=180:
                value=closed_state('SESSION_CHANGED',schema=1);self.last=None
            else:self.last=copy.deepcopy(value)
        elif status in TRANSIENT:
            if self.last is not None and 0<=self.clock()-self.last['observed_utc']<=DISPLAY_TTL:
                value['last_read_only']=copy.deepcopy(self.last)
            else:self.last=None
        else:self.last=None
        if value!=self.last_output:
            self.write(value);self.last_output=copy.deepcopy(value)
        return value
    def checking(self):return self.publish(closed_state('CHECKING',schema=1))
    def intermediate(self,s):
        # Do not replace a complete season preview by an incomplete one during a refresh.
        # A new checkpoint/identity or changed preference is always published immediately.
        if self.last is not None and 'evaluation' in self.last and all(self.last.get(k)==s.get(k) for k in ('pid','nonce','loads','checkpoint','career','date','local_enabled')):
            return self.checking()
        return self.publish(s)


def run(folder,db,save_dir,exe,expected_pid,engine_root=None):
    from wdp_safety_0982 import UnifiedWorker
    from preflight_nativo_auto import NativePreflight
    from continuidad_observada import ContinuityObserver
    continuity=ContinuityObserver()
    from diagnostico_sesion import DiagnosticRecorder,completed_cursor
    from wdp_read_guard_0978 import Trace
    from wdp_cache_0982 import DiskCache
    from identidad_carrera import CareerAdvisor
    trace=Trace(folder/'wdp_0978_etapas.log')
    trace('worker_start')
    profile_dir=Path(os.environ['LOCALAPPDATA'])/'WDP'/'beta_registered'/'profiles' if os.name=='nt' and 'LOCALAPPDATA' in os.environ else None
    engine=engine_root or folder/'wdp0969_engine'
    advanced_worker=UnifiedWorker(engine,config_root=folder,profile_dir=profile_dir,copy_ledger=profile_dir.parent/'registered_copy_cycles.sqlite3' if profile_dir else None,native_runner=NativePreflight(engine.parent/'native'))
    def traced_advanced(*args):
        trace('engine_start'); result=advanced_worker(*args); trace('engine_result',status=result.get('status'));return result
    def traced_probe():
        trace('live_read_start'); result=probe(exe,expected_pid);trace('live_read_ok',players=len(result.get('players',[])));return result
    watcher=SaveWatcher(); challenge=folder/'menu_sesion.json'; out=folder/'menu_estado.json'; req=folder/'menu_preferencia.json'; state=None; next_probe=0; last_session=None; missing_since=None; last_cursor=None
    def write(s):
        # Windows readers may briefly prevent replacement. Retry only the atomic publication.
        for attempt in range(5):
            try:atomic_json(out,s);return
            except PermissionError:
                if attempt==4:raise
                time.sleep(.15*(attempt+1))
    publisher=StatePublisher(write)
    def publish(s):return publisher.publish(s)
    def read_ch():
        # Do not treat a short file replacement/sharing collision as a new game.
        for attempt in range(3):
            try:return read(challenge)
            except (OSError,ValueError):
                if attempt==2:raise
                time.sleep(.1)
    def preferred_name():
        from eventos_guardado import observed_filename,read_event_rows
        try:
            first=read_ch();rows=read_event_rows(folder/'wdp_eventos_guardado.jsonl');last=read_ch()
            if session(first)!=session(last) or not same_observer_cursor(first,last) or last['pid']!=expected_pid:return None
            event=observed_filename(rows,last,now())
            return event[-1] if event and event[4] else None
        except (OSError,ValueError,TypeError,KeyError,AttributeError):return None
    disk_gate=DiskCache(trace,preferred_name=preferred_name)
    from identidad_multifactor import event_hint
    def career_event_reader(gate):
        try:return event_hint(folder/'wdp_eventos_guardado.jsonl',gate,read_ch,now)
        except (OSError,ValueError,TypeError,KeyError,AttributeError):return None
    career_advisor=CareerAdvisor(trace,multifactor=True,event_reader=career_event_reader)
    observation_recorder=None
    fast_capture=nullcontext()
    if os.name=='nt' and 'LOCALAPPDATA' in os.environ:
        from registro_observado import AutomaticObservationRecorder,local_observation_folder
        from auditar_identidad_local import observe_resident
        observation_recorder=AutomaticObservationRecorder(local_observation_folder(),folder,save_dir,folder/'wdp_eventos_guardado.jsonl',read_ch,now,trace,local_identity=observe_resident)
        from captura_save_temprana import FastSaveCapture
        fast_capture=FastSaveCapture(local_observation_folder(),save_dir,folder/'wdp_eventos_guardado.jsonl',read_ch,now,observation_recorder.enabled,expected_pid)
    def intermediate(s):
        nonlocal state
        state=s;publisher.intermediate(s)
    with exclusive_worker(folder/'beta_worker.lock'),fast_capture:
     try:
        with closing(connect(db)) as reg,closing(cache_open(folder/'beta_propuestas.sqlite3')) as cache,closing(open_ledger(folder/'beta_anual.sqlite3')) as ledger:
            diagnostics=DiagnosticRecorder(folder,reg)
            references=read(folder/'indices_historial.json')
            while True:
                t=now()
                try:ch=read_ch();valid=challenge_valid(ch,t) and ch['pid']==expected_pid
                except (OSError,ValueError,TypeError):valid=False
                if not valid:
                    continuity.reset();state=None;last_session=None;last_cursor=None;publish(closed_state('WAITING_SESSION',schema=1));missing_since=missing_since or t
                    # Unity can suspend heartbeats when unfocused. Stay alive while the same FM process exists.
                    if t-missing_since>45:
                        try:
                            if not single_game(expected_pid):return
                        except (OSError,subprocess.SubprocessError):return
                        missing_since=t
                    time.sleep(2);continue
                missing_since=None
                publisher.bind(ch)
                if session(ch)!=last_session:
                    continuity.reset();state=None;next_probe=0;last_session=session(ch);publisher.checking()
                cursor=observer_cursor(ch)
                if cursor is not None and cursor!=last_cursor and completed_cursor(folder/'wdp_eventos_guardado.jsonl',ch):
                    next_probe=0;last_cursor=cursor
                if req.exists():
                    try:
                        r=read(req);req.unlink();ch=read_ch()
                        if state is not None and preference(reg,state,ch,r,now()):
                            state.pop('evaluation',None);publish(state);next_probe=0
                    except (OSError,ValueError,TypeError,KeyError):pass
                if t>=next_probe:
                    publisher.checking();state=None
                    try:
                        trace('cycle_start',loads=ch['loads'])
                        with (folder/'wdp_0978_watchdog.log').open('a',encoding='utf-8') as watchdog:
                            # Read-only cycle. If a native/library call hangs beyond all normal timeouts,
                            # terminate only this companion; Unity can restart it. Never authorize writes.
                            watchdog.write('Cycle UTC '+str(now())+'\n');watchdog.flush()
                            faulthandler.dump_traceback_later(900,file=watchdog,exit=True)
                            try:
                                captured=[]
                                def collect_gate(g,c):captured.append((copy.deepcopy(g),copy.deepcopy(c)))
                                state=integrated_tick(reg,cache,ledger,save_dir,watcher,traced_probe,read_ch,single_game,references,intermediate,folder/'historial_activo.json',pending=req.exists,advanced_worker=traced_advanced,gate_factory=disk_gate,continuity=continuity,event_trace=folder/'wdp_eventos_guardado.jsonl',diagnostic_gate=collect_gate,career_advisor=career_advisor,observation_recorder=observation_recorder)
                                # Rebind to the latest heartbeat before publishing any event hint.
                                if 'event_name_candidate' in state or 'continuity' in state or 'career_identity_candidate' in state:
                                    latest=read_ch()
                                    if not challenge_valid(latest,now()) or session(latest)!=publisher.bound or latest['pid']!=expected_pid:
                                        state.pop('event_name_candidate',None);state.pop('continuity',None);state.pop('career_identity_candidate',None)
                                    else:publisher.bind(latest)
                                published=publish(state);trace('cycle_result',status=state['status'],evaluation=state.get('evaluation_diagnostic'))
                                if captured:
                                    try:
                                        g,anchor=captured[-1]
                                        if diagnostics.capture(g,published,folder/'wdp_eventos_guardado.jsonl',read_ch,anchor,now):trace('diagnostic_bundle_updated')
                                    except Exception as e:
                                        trace('diagnostic_bundle_error',error=type(e).__name__,detail=str(e)[:200])
                            finally:faulthandler.cancel_dump_traceback_later()
                    except Exception as e:
                        continuity.reset();trace('cycle_error',error=type(e).__name__,detail=str(e));state=None;publish(closed_state('WAITING_OR_READ_FAILED',schema=1,error=type(e).__name__,detail=str(e)[:300]))
                    next_probe=now()+60
                time.sleep(2)
     finally:
        publish(closed_state('STOPPED',schema=1))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--folder',type=Path,required=True);p.add_argument('--db',type=Path,required=True);p.add_argument('--saves',type=Path,required=True);p.add_argument('--probe',type=Path,required=True);p.add_argument('--pid',type=int,required=True);p.add_argument('--engine',type=Path);a=p.parse_args();run(a.folder,a.db,a.saves,a.probe,a.pid,a.engine)
