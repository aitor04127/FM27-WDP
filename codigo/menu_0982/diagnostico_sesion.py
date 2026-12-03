"""Local rolling evidence bundle. Never an authorization or production registry.

Only the read-only companion writes this ZIP. No saves, memory, or SQLite writes.
The report links observations, not the actual bytes loaded by the native game.
"""
import hashlib,json,os,tempfile,zipfile
from pathlib import Path
from eventos_guardado import (FLAGS, candidate_hint, latest_run, observer_cursor,
    parse_operations, read_event_rows, same_observer_cursor)
from menu_core import challenge_valid,session

NAME='WDP_DIAGNOSTICO.zip'
LIMIT=24
MAX_RECORD=5*1024*1024
SAFE=('native_save_identity_verified','season_closure_verified','ui_authorized','write_authorized')
GATE_FIELDS=('status','date','players','population','loads','distinct_files','excluded',
             'exclusions','candidates','uncertain','inventory','checkpoint','career','error',
             'registration_authorized','native_lineage_verified','live_writes',*SAFE)


def encoded(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf-8')


def completed_cursor(trace,ch):
    """Avoid an expensive scan just because a request has started."""
    try:
        g=latest_run(read_event_rows(trace));ops,_,complete=parse_operations(g)
        return observer_cursor(ch)==(g[0]['run'],g[-1]['seq']) and g[0]['pid']==ch['pid'] and complete and bool(ops)
    except (OSError,ValueError,TypeError,KeyError,AttributeError):return False


def evidence_hint(gate,rows,ch,t,menu):
    expected='KNOWN_STATE_READ_ONLY' if gate.get('status')=='REGISTERED_POPULATION_CANDIDATE' else gate.get('status')
    if menu.get('status')!=expected:return None
    # Registered population is not native identity either. Reuse exactly the
    # same diagnostic name checks, with a copy only, never modify the live gate.
    if gate.get('status')=='REGISTERED_POPULATION_CANDIDATE':
        gate=dict(gate,status='UNREGISTERED_POPULATION_CANDIDATE')
    try:return candidate_hint(rows,gate,ch,t,diagnostic_max_age=900)
    except (ValueError,TypeError,KeyError,AttributeError):return None


def make_observation(gate,menu,rows,before,after,t):
    if not challenge_valid(before,t) or not challenge_valid(after,t) or session(before)!=session(after):return None
    cur=observer_cursor(after)
    if not cur or not same_observer_cursor(before,after):return None
    g=latest_run(rows)
    if (g[0]['run'],g[-1]['seq'])!=cur or g[0]['pid']!=after['pid']:return None
    if g[-1]['utc']//1000>after['utc']:return None
    if any(gate.get(k) is not False or menu.get(k) is not False for k in SAFE):return None
    if gate.get('registration_authorized') is not False or gate.get('native_lineage_verified') is not False:return None
    if gate.get('loads',after['loads'])!=after['loads']:return None
    # Published known state must still belong to this session. Ambiguous results
    # have no session fields, so they are bound by the caller's checked cursor.
    if any(k in menu and menu[k]!=after[k] for k in ('pid','nonce','loads')):return None
    gate={k:gate[k] for k in GATE_FIELDS if k in gate}
    hint=evidence_hint(gate,g,after,t,menu)
    return dict(schema=1,captured_utc=t,challenge=after,gate=gate,menu=menu,events=g,
                hint=hint,registration_authorized=False,**FLAGS)


def candidate(observation):
    hint=observation.get('hint')
    if not hint:return None
    sha=hint['checkpoint_candidate']
    matches=[c for c in observation['gate'].get('candidates',[]) if c['sha']==sha]
    return matches[0] if len(matches)==1 else None


def summarize(records):
    groups={};edges=[];rejected=[]
    # Revalidate captured observations instead of trusting a persisted hint.
    usable=[]
    for r in records:
        h=evidence_hint(r['gate'],r['events'],r['challenge'],r['captured_utc'],r['menu'])
        if h!=r.get('hint') or not h:continue
        c=candidate(r);word=c.get('disk_identity_candidate') if c else None
        if type(word) is not int or not 0<word<2**32:continue
        groups.setdefault(str(word),set()).add(c['sha']);usable.append((r,h,c,word))
    for i,(r,h,c,word) in enumerate(usable):
        if h['operation']!='SAVE':continue
        for old,oh,oc,ow in reversed(usable[:i]):
            if session(old['challenge'])!=session(r['challenge']):continue
            if oh['run']!=h['run'] or oh['completion_seqs'][-1]>=h['request_seq']:continue
            # Only a single complete next SAVE, no intervening load/save.
            if oh['completion_seqs'][-1]+1!=h['request_seq']:continue
            if r['events'][:len(old['events'])]!=old['events']:continue
            if not 0<=r['captured_utc']-old['captured_utc']<=86400:continue
            if old['captured_utc']>r['events'][h['request_seq']-1]['utc']//1000:continue
            if ow!=word or old['gate'].get('date',0)>r['gate'].get('date',0):continue
            if oc['sha']==c['sha']:continue
            # Save As: require the old bytes at their old path in both captures.
            # Normal Save: permit a *diagnostic* edge only when the independently
            # observed destination is the same absolute path, now a different SHA.
            # It is never a proof of native parentage or authorization.
            aliases=oc.get('aliases',[])
            retained=(len(aliases)==1 and old['gate'].get('inventory',{}).get(oc['sha'])==aliases and r['gate'].get('inventory',{}).get(oc['sha'])==aliases)
            overwrite=False
            if not retained:
                from registro_observado import observed_path,path_key
                a,b=observed_path(old),observed_path(r)
                if a is None or b is None or a[0]!=b[0]:continue
                def at_path(g,key):
                    return [sha for sha,paths in g['inventory'].items() for path in paths if path_key(path)==key]
                if at_path(old['gate'],a[0])!=[oc['sha']] or at_path(r['gate'],b[0])!=[c['sha']]:continue
                overwrite=True
            pair=h.get('observed_save_pair')
            if pair and (pair['source_sha'],pair['destination_sha'])!=(oc['sha'],c['sha']):continue
            edge=dict(source_sha=oc['sha'],destination_sha=c['sha'],disk_identity_candidate=word,
                      source_operation=oh['operation'],run=h['run'],source_seq=oh['completion_seqs'][-1],save_seq=h['completion_seqs'][-1],
                      source_observed_utc=old['captured_utc'],destination_observed_utc=r['captured_utc'],
                      status='PERSISTED_OBSERVED_TRANSITION_ONLY',source_bytes_at_load_verified=False,
                      registration_authorized=False,**FLAGS)
            if overwrite:edge['transition_kind']='SAME_PATH_NEW_CONTENT_CANDIDATE'
            if edge not in edges:edges.append(edge)
            break
        else:rejected.append(dict(run=h['run'],save_seq=h['completion_seqs'][-1],reason='NO_MATCHING_PRIOR_OBSERVATION'))
    return dict(schema=1,status='LOCAL_DIAGNOSTIC_ONLY',observations=len(records),
                identity_candidate_groups={k:sorted(v) for k,v in sorted(groups.items())},observed_transitions=edges,
                unresolved_saves=rejected,registration_authorized=False,**FLAGS)


class DiagnosticRecorder:
    def __init__(self,folder,registry=None):self.path=Path(folder)/NAME;self.registry=registry
    def load(self):
        if not self.path.exists():return []
        with zipfile.ZipFile(self.path) as z:
            entries=z.infolist()
            if len(entries)>LIMIT+2 or len({e.filename for e in entries})!=len(entries):raise ValueError('Invalid diagnostic ZIP')
            if any(e.file_size>MAX_RECORD for e in entries):raise ValueError('Diagnostic entry too large')
            manifest=json.loads(z.read('manifest.json'))
            names=manifest['observations']
            if not isinstance(names,list) or len(names)>LIMIT or set(e.filename for e in entries)!=set(names)|{'manifest.json','resumen.json'}:raise ValueError('Invalid diagnostic manifest')
            if hashlib.sha256(z.read('resumen.json')).hexdigest()!=manifest['sha256']['resumen.json']:raise ValueError('Diagnostic summary hash mismatch')
            out=[]
            for i,n in enumerate(names):
                if n!=f'observaciones/{i+1:02d}.json':raise ValueError('Invalid observation name')
                raw=z.read(n)
                if hashlib.sha256(raw).hexdigest()!=manifest['sha256'][n]:raise ValueError('Diagnostic hash mismatch')
                out.append(json.loads(raw))
            return out
    def append(self,record):
        if record is None:return False
        raw=encoded(record)
        if len(raw)>MAX_RECORD:raise ValueError('Observation too large')
        records=self.load()
        # Avoid growing the bundle every 60s for an unchanged result. Keep the
        # first coherent observation at each cursor, unless actual gate/menu evidence changes.
        def signature(r):
            menu=r['menu'];h=r.get('hint') or {}
            # Preserve a newly corroborated contextual profile at an existing cursor.
            from registro_observado import profile_from_observation
            profile=profile_from_observation(r)
            return (profile[:2] if profile else None,menu.get('capture_origin'),session(r['challenge']),observer_cursor(r['challenge']),r['gate'],
                    menu.get('status'),menu.get('evaluation_diagnostic'),h.get('checkpoint_candidate'),h.get('observed_save_pair'))
        duplicate=bool(records and signature(records[-1])==signature(record))
        if duplicate and self.registry is None:return False
        if not duplicate:records=(records+[record])[-LIMIT:]
        items={f'observaciones/{i+1:02d}.json':encoded(r) for i,r in enumerate(records)}
        summary=summarize(records)
        if self.registry is not None:
            from registro_observado import project
            summary['registry_projection']=project(self.path.parent,records,self.registry)
        items['resumen.json']=encoded(summary)
        if duplicate:
            with zipfile.ZipFile(self.path) as old:
                if old.read('resumen.json')==items['resumen.json']:return False
        manifest=dict(schema=1,observations=[n for n in items if n.startswith('observaciones/')],
                      sha256={n:hashlib.sha256(v).hexdigest() for n,v in items.items()},
                      registration_authorized=False,**FLAGS)
        fd,tmp=tempfile.mkstemp(prefix='wdp-diagnostic-',suffix='.tmp',dir=self.path.parent);os.close(fd)
        try:
            with zipfile.ZipFile(tmp,'w',compression=zipfile.ZIP_DEFLATED) as z:
                for name,data in items.items():z.writestr(name,data)
                z.writestr('manifest.json',encoded(manifest))
            os.replace(tmp,self.path)
        finally:Path(tmp).unlink(missing_ok=True)
        return True
    def capture(self,gate,menu,trace,read_ch,start,clock):
        before=read_ch();rows=read_event_rows(trace);after=read_ch();t=clock()
        if session(start)!=session(before) or not same_observer_cursor(start,before):return False
        return self.append(make_observation(gate,menu,rows,before,after,t))
