"""Read-only FM companion bridge. Local career preference only, never a game write/token."""
import argparse,csv,datetime as dt,json,os,subprocess,time,uuid
from pathlib import Path
from contextlib import closing
from collections import Counter,defaultdict
from automatizacion import atomic_json,closed_state,SaveWatcher,resolve,probe
from registro import connect,history,set_enabled
from history_export import publish_history
from puente_temporada import menu_projection

TTL=180

def now(): return int(time.time())
def read(p): return json.loads(p.read_text(encoding='utf-8-sig'))
def challenge_valid(ch,t):
    return (isinstance(ch,dict) and ch.get('schema')==1 and type(ch.get('pid')) is int and ch['pid']>0 and
            isinstance(ch.get('nonce'),str) and len(ch['nonce'])==32 and type(ch.get('loads')) is int and ch['loads']>0 and
            type(ch.get('utc')) is int and 0<=t-ch['utc']<=15)
def session(ch): return (ch['pid'],ch['nonce'],ch['loads'])
def single_game(pid):
    result=subprocess.run(['tasklist','/FI','IMAGENAME eq fm.exe','/FO','CSV','/NH'],capture_output=True,text=True,check=True,timeout=10,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    pids=[int(r[1]) for r in csv.reader(result.stdout.splitlines()) if len(r)>1 and r[0].lower()=='fm.exe' and r[1].isdigit()]
    return pids==[pid]
def summarize(c,state,ch,t):
    r=closed_state(state['status'],schema=1,observed_utc=t,generation=uuid.uuid4().hex,pid=ch['pid'],nonce=ch['nonce'],loads=ch['loads'])
    if state['status']!='KNOWN_STATE_READ_ONLY': return r
    sha=state['checkpoint']; rows=history(c,sha); counts=defaultdict(Counter)
    for x in rows:
        a=counts[x['season']];a['evaluated']+=1
        for k in ('ca_up','ca_down','ca_same','pa_up','pa_down','pa_same'): a.setdefault(k,0)
        for key in ('ca','pa'):
            d=x['delta_'+key];a[key+('_up' if d>0 else '_down' if d<0 else '_same')]+=1
    career=c.execute('SELECT label,enabled FROM career WHERE id=?',(state['career'],)).fetchone()
    r.update(checkpoint=sha,career=state['career'],label=career['label'],local_enabled=bool(career['enabled']),date=state['date'],count=state['count'],history_count=len(rows),seasons=[dict(season=k,**v) for k,v in sorted(counts.items(),reverse=True)],preview=state['preview'])
    return r

def preference(c,state,ch,request,t):
    """Only a local SQLite preference. A known population is not a native identity."""
    if not challenge_valid(ch,t) or state.get('status')!='KNOWN_STATE_READ_ONLY' or state.get('write_authorized') is not False: return False
    if not 0<=t-state.get('observed_utc',-TTL-1)<=TTL:return False
    if any(state.get(k)!=ch.get(k) for k in ('pid','nonce','loads')):return False
    if not isinstance(request,dict) or request.get('schema')!=1 or type(request.get('enabled')) is not bool:return False
    if any(request.get(k)!=state.get(k) for k in ('generation','career','checkpoint','pid','nonce','loads')):return False
    if type(request.get('utc')) is not int or not 0<=t-request['utc']<=30:return False
    set_enabled(c,state['career'],request['enabled']);state['local_enabled']=request['enabled'];state['generation']=uuid.uuid4().hex
    return True

