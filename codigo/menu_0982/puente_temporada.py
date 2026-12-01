"""Session-bound read-only adapter for the side menu. No history publication or writes."""
import time
from coordinador_temporada import tick,cache_get
from registro_anual import reserve
from automatizacion import closed_state
TTL=180

def valid(ch,now):
 return isinstance(ch,dict) and ch.get('schema')==1 and type(ch.get('pid')) is int and ch['pid']>0 and isinstance(ch.get('nonce'),str) and len(ch['nonce'])==32 and type(ch.get('loads')) is int and ch['loads']>0 and type(ch.get('utc')) is int and 0<=now-ch['utc']<=15

def token(ch):return tuple(ch[k] for k in ('pid','nonce','loads'))

def cycle(reg,cache,ledger,folder,watcher,read,challenge,pid_check,extractor=None,clock=lambda:int(time.time()),file_guard=None):
 ch=challenge()
 if not valid(ch,clock()) or not pid_check(ch['pid']):return closed_state('WAITING_SESSION')
 def guarded_read():
  before=challenge()
  if not valid(before,clock()) or token(before)!=token(ch) or not pid_check(ch['pid']):raise ValueError('Sesion cambiada')
  s=read();after=challenge()
  if not valid(after,clock()) or token(after)!=token(ch) or s.get('saves_loaded')!=ch['loads'] or not pid_check(ch['pid']):raise ValueError('Sesion cambiada')
  return s
 if file_guard is not None:
  gate=file_guard(guarded_read,None)
  if gate['status']!='REGISTERED_POPULATION_CANDIDATE':return gate
 state=tick(reg,cache,folder,watcher,guarded_read,**({'extractor':extractor} if extractor else {}))
 if state['status'] not in ('PREVIEW_READY','PREVIEW_CACHED'):return state
 after=challenge()
 if not valid(after,clock()) or token(after)!=token(ch) or not pid_check(ch['pid']):return closed_state('SESSION_CHANGED')
 if file_guard is not None:
  gate=file_guard(guarded_read,state)
  if gate['status']!='REGISTERED_POPULATION_CANDIDATE':return gate
 payload=cache_get(cache,state['baseline'],state['checkpoint']);annual=reserve(reg,ledger,state,payload)
 last=challenge()
 if not valid(last,clock()) or token(last)!=token(ch) or not pid_check(ch['pid']):return closed_state('SESSION_CHANGED')
 return dict(state,annual=annual,schema=1,pid=ch['pid'],nonce=ch['nonce'],loads=ch['loads'],observed_utc=clock())

def menu_projection(state,worker,ch,now):
 """Consume only matching fresh read-only output, never copy authorization or history."""
 blocked=dict(status='WAITING_GENERIC_PREVIEW',write_authorized=False)
 if not valid(ch,now) or state.get('status')!='KNOWN_STATE_READ_ONLY' or state.get('local_enabled') is not True:return blocked
 if worker.get('status') not in ('PREVIEW_READY','PREVIEW_CACHED') or any(worker.get(k) is not False for k in ('write_authorized','native_save_identity_verified','season_closure_verified')):return blocked
 if type(worker.get('observed_utc')) is not int or not 0<=now-worker['observed_utc']<=TTL:return blocked
 if any(state.get(k)!=worker.get(k) for k in ('career','checkpoint','date')) or state.get('count')!=worker.get('players') or any(worker.get(k)!=ch.get(k) or state.get(k)!=ch.get(k) for k in ('pid','nonce','loads')):return blocked
 annual=worker.get('annual',{})
 if annual.get('status')!='ANNUAL_PREVIEW_ONLY' or annual.get('checkpoint')!=state['checkpoint'] or annual.get('career')!=state['career'] or annual.get('write_authorized') is not False:return blocked
 return dict(status='PREVIEW_CACHED',evaluated=worker['evaluated'],metrics=worker['metrics'],annual_counts=annual['counts'],write_authorized=False,season_closure_verified=False,native_save_identity_verified=False)
