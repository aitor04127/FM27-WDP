"""Durable observed lineage, isolated from the production registry.

An exact registered SHA can anchor a component to an existing WDP UUID, but
observations never register checkpoints, assign parents or authorize writes.
Only edges derived from coherent observations connect files, not opaque words.
"""
import sqlite3
import hashlib,json,os
import ntpath,posixpath
from pathlib import PureWindowsPath, PurePosixPath
from contextlib import closing
from pathlib import Path
from registro import hex_valid,date_valid

NAME='wdp_linaje_observado.sqlite3'
FLAGS=dict(registration_authorized=False,native_save_identity_verified=False,
           native_lineage_verified=False,write_authorized=False,game_writes=0)
SCHEMA='''
CREATE TABLE IF NOT EXISTS observed_node(sha TEXT PRIMARY KEY, word INTEGER NOT NULL, date INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS observed_edge(source TEXT NOT NULL REFERENCES observed_node(sha), destination TEXT NOT NULL REFERENCES observed_node(sha), run TEXT NOT NULL, seq INTEGER NOT NULL, PRIMARY KEY(source,destination,run,seq));
CREATE TABLE IF NOT EXISTS observed_conflict(sha TEXT PRIMARY KEY REFERENCES observed_node(sha));
CREATE TABLE IF NOT EXISTS observed_context(sha TEXT NOT NULL REFERENCES observed_node(sha), digest TEXT NOT NULL, profile_json TEXT NOT NULL, first_utc INTEGER NOT NULL, last_utc INTEGER NOT NULL, PRIMARY KEY(sha,digest));
CREATE TABLE IF NOT EXISTS observed_receipt(digest TEXT PRIMARY KEY, sha TEXT NOT NULL REFERENCES observed_node(sha), receipt_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS observed_path(path_key TEXT NOT NULL, sha TEXT NOT NULL REFERENCES observed_node(sha), path TEXT NOT NULL, first_utc INTEGER NOT NULL, last_utc INTEGER NOT NULL, PRIMARY KEY(path_key,sha));
'''


def path_key(path):
    """Only absolute paths can be indexed; basename-only archival evidence cannot."""
    if not isinstance(path,str) or not path or '\x00' in path:return None
    if PureWindowsPath(path).is_absolute():
        # Do not silently interpret device paths or alternate data streams.
        if path.replace('/','\\').startswith(('\\\\?\\','\\\\.\\')):return None
        value=ntpath.normcase(ntpath.normpath(path))
        if ':' in ntpath.splitdrive(value)[1] or not value.endswith('.fm'):return None
        return 'win:'+value
    if PurePosixPath(path).is_absolute() and path.lower().endswith('.fm'):
        return 'posix:'+posixpath.normpath(path)
    return None


def observed_path(record):
    from eventos_guardado import observed_filename,name_hash
    from diagnostico_sesion import candidate
    c=candidate(record)
    event=observed_filename(record['events'],record['challenge'],record['captured_utc'],diagnostic_max_age=900)
    if not c or not event or not event[4]:return None
    matches=[p for p in record['gate']['inventory'].get(c['sha'],[]) if name_hash(p)==event[-1]]
    if len(matches)!=1:return None
    path=matches[0];key=path_key(path)
    return (key,c['sha'],path,record['captured_utc'],record['captured_utc']) if key else None


def path_summary(rows,nodes,components):
    """Lookup aliases by path, retain every observed SHA, never join by filename."""
    by_sha={sha:component for component in components for sha in component['files']}
    paths={}
    for key,sha,path,first,last in rows:
        component=by_sha[sha]
        paths.setdefault(key,[]).append(dict(sha=sha,path=path,first_utc=first,last_utc=last,
            word=nodes[sha][0],date=nodes[sha][1],career_candidate=component['career_candidate'],component_status=component['status']))
    out={}
    for key,versions in sorted(paths.items()):
        versions.sort(key=lambda v:(v['last_utc'],v['sha']),reverse=True)
        words={v['word'] for v in versions};careers={v['career_candidate'] for v in versions if v['career_candidate'] is not None}
        if len(words)>1 or len(careers)>1 or any(v['component_status']=='CONFLICT' for v in versions):status='PATH_CONFLICT_RECHECK_CONTENT'
        elif len(versions)>1:status='MULTIPLE_VERSIONS_RECHECK_CONTENT'
        else:status='OBSERVED_PATH_CANDIDATE_ONLY'
        out[key]=dict(status=status,versions=versions,**FLAGS)
    return out


def local_observation_folder():
    return Path(os.environ['LOCALAPPDATA'])/'WDP'/'identidad_observada'


def profile_from_observation(record):
    """Store contextual evidence only when bound to the reconstructed event/SHA.
    Profiles never establish an edge, an anchor or an authorization.
    """
    from identidad_carrera import FLAGS as ADVICE_FLAGS
    from identidad_multifactor import profile_key
    from diagnostico_sesion import candidate,encoded
    try:
        h=record['hint'];c=candidate(record);advice=record['menu']['career_identity_candidate']
        multi=advice['multifactor']
        if not h or not c or h['event_cursor_correlated'] is not True or not 0<=record['captured_utc']-h['event_utc']<=180:return None
        if any(type(x.get(k)) is not type(v) or x[k]!=v for x in (advice,multi) for k,v in ADVICE_FLAGS.items()):return None
        if multi['status']!='MULTIFACTOR_FILE_CANDIDATE_ONLY' or multi['file_candidate']!=c['sha'] or multi['name_observation']!='CORRELATED_EVENT_AND_FULL_POPULATION':return None
        if multi['selected_parent'] is not None or multi['selected_checkpoint'] is not None:return None
        if advice.get('status') not in ('CAREER_CANDIDATE_ONLY','UNKNOWN_CAREER_CANDIDATE','EXACT_REGISTERED_POPULATION_CANDIDATE','NAME_VARIANT_REGISTERED_POPULATION_CANDIDATE'):return None
        if any(multi['event'].get(k)!=h[k] for k in ('operation','run','request_seq','loads','pid','nonce','event_utc','observer_cursor')):return None
        selected=[x for x in multi['candidates'] if x['sha']==c['sha']]
        if len(selected)!=1 or c['undecoded']!=0 or c['matched']!=record['gate']['players']:return None
        p=selected[0]['profile']
        if (p['sha'],p['date'],p['disk_word_candidate'],p['source'])!=(c['sha'],record['gate']['date'],c['disk_identity_candidate'],'disk_summary_not_live'):return None
        settings,_=profile_key(p)
        if p['configuration_hash']!=hashlib.sha256(json.dumps(settings,ensure_ascii=False,separators=(',',':')).encode()).hexdigest():return None
        raw=encoded(p);t=record['captured_utc']
        return (c['sha'],hashlib.sha256(raw).hexdigest(),raw.decode(),t,t)
    except (KeyError,ValueError,TypeError,AttributeError):return None


def full_observation_receipt(record):
    """Provenance of a revalidated full observation, not native proof.
    Stored apart from graph edges; partial and legacy unprofiled rows cannot enter.
    """
    from diagnostico_sesion import encoded
    profile=profile_from_observation(record)
    if profile is None:return None
    origin=record['menu'].get('capture_origin')
    if origin not in ('CLI_MULTIFACTOR_READ_ONLY','MENU_MULTIFACTOR_READ_ONLY'):return None
    h=record['hint'];c=record['challenge']
    receipt=dict(schema=1,scope='observed_capture_provenance_only',sha=profile[0],profile_digest=profile[1],
                 origin=origin,operation=h['operation'],run=h['run'],seq=h['completion_seqs'][-1],
                 request_seq=h['request_seq'],pid=c['pid'],nonce=c['nonce'],loads=c['loads'],
                 captured_utc=record['captured_utc'],**FLAGS)
    raw=encoded(receipt)
    return hashlib.sha256(raw).hexdigest(),profile[0],raw.decode()


PARTIAL_NAME='wdp_identidad_parcial.sqlite3'


def capture_partial(folder,gate,advice,trace,read_ch,start,clock,guard,origin):
    """Store a fresh partial LOAD receipt, never in the lineage graph.
    No replay into production, no SAVE edges, no promotion of missing players.
    """
    from identidad_carrera import FLAGS as AF
    from identidad_multifactor import event_hint, profile_key, SUPPORTED
    from eventos_guardado import same_observer_cursor
    from menu_core import session, challenge_valid
    from diagnostico_sesion import encoded
    from menu_bridge import exclusive_worker
    base=dict(status='OBSERVATION_NOT_RECORDED',**FLAGS)
    if origin not in ('CLI_MULTIFACTOR_READ_ONLY','MENU_MULTIFACTOR_READ_ONLY'):return base
    def validate():
        guard(); ch=read_ch();t=clock()
        if not challenge_valid(ch,t) or session(start)!=session(ch) or not same_observer_cursor(start,ch):return None
        h=event_hint(trace,gate,read_ch,clock)
        if not h or h['status']!='EVENT_NAME_PARTIAL_POPULATION_CANDIDATE_ONLY' or not same_observer_cursor(h,ch):return None
        m=advice['multifactor'];sha=hex_valid(h['partial_file_candidate'])
        if advice.get('status') not in SUPPORTED or any(type(x.get(k)) is not type(v) or x[k]!=v for x in (advice,m) for k,v in AF.items()):return None
        if m['status']!='MULTIFACTOR_PARTIAL_FILE_CANDIDATE_ONLY' or m['name_observation']!='CORRELATED_EVENT_AND_PARTIAL_POPULATION' or m['file_candidate'] is not None or m['selected_parent'] is not None or m['selected_checkpoint'] is not None or m['partial_file_candidate']!=sha:return None
        if m.get('career_candidate')!=advice.get('career_candidate'):return None
        keys=('operation','run','request_seq','loads','pid','nonce','event_utc','observer_cursor')
        if any(m['event'].get(k)!=h[k] for k in keys):return None
        cov={k:h[k] for k in ('matched','undecoded','players')}
        if m['partial_coverage']!=cov:return None
        cs=[c for c in gate['candidates'] if c['sha']==sha];ms=[c for c in m['candidates'] if c['sha']==sha]
        if len(cs)!=1 or len(ms)!=1:return None
        c=cs[0]; mc=ms[0]; p=mc['profile'];date=date_valid(gate['date']);word=c['disk_identity_candidate']
        if (mc['matched'],mc['undecoded'],mc['date'],mc['disk_word_candidate'])!=(h['matched'],h['undecoded'],date,word):return None
        if type(word) is not int or not 0<word<2**32:return None
        if (p['sha'],p['date'],p['disk_word_candidate'],p['source'])!=(sha,date,word,'disk_summary_not_live'):return None
        settings,_=profile_key(p)
        if p['configuration_hash']!=hashlib.sha256(json.dumps(settings,ensure_ascii=False,separators=(',',':')).encode()).hexdigest():return None
        receipt=dict(schema=1,scope='partial_load_advisory_only',sha=sha,date=date,word=word,career_candidate=advice.get('career_candidate'),coverage=cov,
                     profile=p,event={k:h[k] for k in keys},origin=origin,**AF)
        guard();last=read_ch()
        if session(ch)!=session(last) or not same_observer_cursor(ch,last) or not challenge_valid(last,clock()) or not 0<=clock()-h['event_utc']<=180:return None
        return receipt
    try:receipt=validate()
    except (OSError,ValueError,TypeError,KeyError,AttributeError):return base
    if receipt is None:return base
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    with exclusive_worker(folder/'observation.lock'):
        try:again=validate()
        except (OSError,ValueError,TypeError,KeyError,AttributeError):return base
        if again!=receipt:return base
        raw=encoded(receipt);digest=hashlib.sha256(raw).hexdigest()
        # Distinct from NAME: no graph reader can accidentally promote this record.
        with closing(sqlite3.connect(folder/PARTIAL_NAME)) as db,db:
            db.execute('CREATE TABLE IF NOT EXISTS partial_load(digest TEXT PRIMARY KEY, sha TEXT NOT NULL, receipt_json TEXT NOT NULL)')
            cur=db.execute('INSERT OR IGNORE INTO partial_load VALUES(?,?,?)',(digest,receipt['sha'],raw.decode()))
            updated=cur.rowcount==1
    return dict(base,status='PARTIAL_OBSERVATION_RECORDED' if updated else 'PARTIAL_OBSERVATION_ALREADY_RECORDED',
                partial_file_candidate=receipt['sha'],operation='LOAD',partial_coverage=receipt['coverage'],receipt_digest=digest,folder=str(folder))


def capture_multifactor(folder,registry,gate,advice,trace,read_ch,start,clock,guard,*,origin='CLI_MULTIFACTOR_READ_ONLY'):
    """Shared recording into the isolated observed store, never production.
    Complete observations use the graph; partial LOADs use a separate receipt store.
    """
    from diagnostico_sesion import DiagnosticRecorder,make_observation
    from automatizacion import closed_state
    from eventos_guardado import read_event_rows,same_observer_cursor
    from menu_core import session
    from menu_bridge import exclusive_worker
    base=dict(status='OBSERVATION_NOT_RECORDED',**FLAGS)
    if origin not in ('CLI_MULTIFACTOR_READ_ONLY','MENU_MULTIFACTOR_READ_ONLY'):raise ValueError('Origen de captura no permitido')
    if advice.get('multifactor',{}).get('status')=='MULTIFACTOR_PARTIAL_FILE_CANDIDATE_ONLY':
        return capture_partial(folder,gate,advice,trace,read_ch,start,clock,guard,origin)
    if advice.get('multifactor',{}).get('status')!='MULTIFACTOR_FILE_CANDIDATE_ONLY':return base
    guard();before=read_ch();rows=read_event_rows(trace);after=read_ch();t=clock();guard()
    if session(start)!=session(before) or not same_observer_cursor(start,before):return base
    status='KNOWN_STATE_READ_ONLY' if gate['status']=='REGISTERED_POPULATION_CANDIDATE' else gate['status']
    menu=closed_state(status,schema=1,capture_origin=origin,career_identity_candidate=advice)
    record=make_observation(gate,menu,rows,before,after,t)
    if record is None or profile_from_observation(record) is None:return base
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    with exclusive_worker(folder/'observation.lock'):
        guard()
        last=read_ch()
        if session(after)!=session(last) or not same_observer_cursor(after,last) or not 0<=clock()-record['hint']['event_utc']<=180:return base
        updated=DiagnosticRecorder(folder,registry).append(record)
    return dict(status='OBSERVATION_RECORDED' if updated else 'OBSERVATION_ALREADY_RECORDED',
                file_candidate=advice['multifactor']['file_candidate'],operation=record['hint']['operation'],folder=str(folder),**FLAGS)



AUTO_FLAG='automatic_observation.enabled'
AUTO_TOKEN='WDP_OBSERVED_IDENTITY_V1'


class AutomaticObservationRecorder:
    """Opt-in menu adapter; reuse the shared capture/lock/store and never
    publish its result as authority. An unchanged successful cursor is skipped.
    No marker, stale event, or non-unique file means no automatic observation.
    Partial LOADs are stored separately and never enter the graph.
    """
    def __init__(self, folder, plugin, saves, event_trace, read_ch, clock, trace, *, local_identity=None):
        self.folder=Path(folder);self.plugin=Path(plugin);self.saves=Path(saves)
        self.event_trace=event_trace;self.read_ch=read_ch;self.clock=clock;self.trace=trace
        self.last=None;self.local_identity=local_identity

    def enabled(self):
        try:
            target=self.folder.resolve()
            if any(target.is_relative_to(p.resolve()) or p.resolve().is_relative_to(target) for p in (self.plugin,self.saves)):return False
            flag=self.folder/AUTO_FLAG
            return flag.is_file() and flag.stat().st_size<=128 and flag.read_text(encoding='ascii').strip()==AUTO_TOKEN
        except (OSError,ValueError,UnicodeError):return False

    def wants(self,gate,anchor):
        from identidad_multifactor import event_hint
        from eventos_guardado import observer_cursor,same_observer_cursor
        from menu_core import session,challenge_valid
        try:
            if not self.enabled():return False
            key=(session(anchor),observer_cursor(anchor))
            if key[1] is None or key==self.last:return False
            current=self.read_ch()
            if not challenge_valid(current,self.clock()) or session(current)!=key[0] or not same_observer_cursor(anchor,current):return False
            hint=event_hint(self.event_trace,gate,self.read_ch,self.clock)
            if not hint or not same_observer_cursor(hint,anchor):return False
            if hint.get('status')=='EVENT_NAME_PARTIAL_POPULATION_CANDIDATE_ONLY':return True
            if hint.get('status')!='EVENT_NAME_POPULATION_CANDIDATE_ONLY':return False
            c=[c for c in gate.get('candidates',[]) if c['sha']==hint['checkpoint_candidate']]
            return len(c)==1 and c[0]['undecoded']==0 and c[0]['matched']==gate['players']
        except (OSError,ValueError,TypeError,KeyError,AttributeError):return False

    def record(self,registry,gate,advice,anchor,guard):
        from eventos_guardado import observer_cursor,same_observer_cursor
        from menu_core import session
        if not self.wants(gate,anchor):return None
        def checked():
            guard()
            if not self.enabled():raise ValueError('Observacion automatica desactivada')
            if not same_observer_cursor(anchor,self.read_ch()):raise ValueError('Cursor cambiado')
        r=capture_multifactor(self.folder,registry,gate,advice,self.event_trace,self.read_ch,anchor,self.clock,checked,origin='MENU_MULTIFACTOR_READ_ONLY')
        if r['status'] in ('OBSERVATION_RECORDED','OBSERVATION_ALREADY_RECORDED','PARTIAL_OBSERVATION_RECORDED','PARTIAL_OBSERVATION_ALREADY_RECORDED'):
            self.last=(session(anchor),observer_cursor(anchor))
        self.trace('automatic_observation',status=r['status'])
        if self.local_identity is not None and r['status'] in ('OBSERVATION_RECORDED','OBSERVATION_ALREADY_RECORDED'):
            try:
                result=self.local_identity(self.plugin,self.folder,r,anchor,checked)
                self.trace('automatic_local_identity',status=result['status'],sha=r['file_candidate'],
                           local_observed_uuid=result.get('local_observed_uuid'),calendar=result.get('calendar_candidate'),
                           annual_candidate=result.get('annual_candidate'))
            except Exception as e:
                self.trace('automatic_local_identity_error',error=type(e).__name__,detail=str(e)[:200])
        return r

def project(folder, records, registry):
    # Import here to avoid a circular import with the diagnostic recorder.
    from diagnostico_sesion import summarize, candidate, make_observation
    nodes={}; conflicts=set(); valid=[]; paths=[]; profiles=[]; receipts=[]
    for r in records:
        reconstructed=make_observation(r['gate'],r['menu'],r['events'],r['challenge'],r['challenge'],r['captured_utc'])
        if reconstructed is None or reconstructed!=r:continue
        c=candidate(r)
        if c is None:continue
        word=c.get('disk_identity_candidate')
        if type(word) is not int or not 0<word<2**32:continue
        sha=hex_valid(c['sha']);date=date_valid(r['gate']['date']);meta=(word,date)
        if sha in nodes and nodes[sha]!=meta:conflicts.add(sha)
        else:nodes[sha]=meta
        valid.append(r)
        path=observed_path(r)
        if path is not None:paths.append(path)
        profile=profile_from_observation(r)
        if profile is not None:
            profiles.append(profile)
            receipt=full_observation_receipt(r)
            if receipt is not None:receipts.append(receipt)
    edges=summarize(valid)['observed_transitions']
    path=Path(folder)/NAME
    with closing(sqlite3.connect(path,timeout=10)) as db:
        db.execute('PRAGMA foreign_keys=ON');db.executescript(SCHEMA)
        with db:
            db.execute('BEGIN IMMEDIATE')
            for sha,meta in nodes.items():
                db.execute('INSERT OR IGNORE INTO observed_node VALUES(?,?,?)',(sha,*meta))
                if db.execute('SELECT word,date FROM observed_node WHERE sha=?',(sha,)).fetchone()!=meta:conflicts.add(sha)
            for sha in conflicts:db.execute('INSERT OR IGNORE INTO observed_conflict VALUES(?)',(sha,))
            for e in edges:
                db.execute('INSERT OR IGNORE INTO observed_edge VALUES(?,?,?,?)',(e['source_sha'],e['destination_sha'],e['run'],e['save_seq']))
            for path in paths:
                db.execute('''INSERT INTO observed_path VALUES(?,?,?,?,?) ON CONFLICT(path_key,sha) DO UPDATE SET first_utc=min(first_utc,excluded.first_utc),last_utc=max(last_utc,excluded.last_utc)''',path)
            for profile in profiles:
                db.execute('''INSERT INTO observed_context VALUES(?,?,?,?,?) ON CONFLICT(sha,digest) DO UPDATE SET first_utc=min(first_utc,excluded.first_utc),last_utc=max(last_utc,excluded.last_utc)''',profile)
            for receipt in receipts:
                db.execute('INSERT OR IGNORE INTO observed_receipt VALUES(?,?,?)',receipt)
            profile_rows=list(db.execute('SELECT sha,digest,first_utc,last_utc FROM observed_context ORDER BY sha,digest'))
            path_rows=list(db.execute('SELECT path_key,sha,path,first_utc,last_utc FROM observed_path'))
            stored={sha:(word,date) for sha,word,date in db.execute('SELECT * FROM observed_node')}
            links=list(db.execute('SELECT DISTINCT source,destination FROM observed_edge ORDER BY source,destination'))
            conflicts={x[0] for x in db.execute('SELECT sha FROM observed_conflict')}
        result=resolve(stored,links,conflicts,registry)
        result['path_index']=path_summary(path_rows,stored,result['components'])
        result['context_references']=[dict(sha=sha,digest=digest,first_utc=first,last_utc=last) for sha,digest,first,last in profile_rows]
        return result


def resolve(nodes, links, conflicts, registry):
    adj={sha:set() for sha in nodes};parents={sha:set() for sha in nodes};children={sha:set() for sha in nodes}
    for a,b in links:
        adj[a].add(b);adj[b].add(a);parents[b].add(a);children[a].add(b)
    # Read exact registered hashes only. No opaque-word lookup or production mutation.
    registered={}
    for sha in nodes:
        row=registry.execute('SELECT career,parent,date FROM checkpoint WHERE sha=?',(sha,)).fetchone()
        if row is not None:registered[sha]=tuple(row)
    remaining=set(nodes);components=[]
    while remaining:
        todo=[min(remaining)];members=set()
        while todo:
            sha=todo.pop()
            if sha in members:continue
            members.add(sha);todo.extend(adj[sha]-members)
        remaining-=members
        anchors={s:registered[s][0] for s in members if s in registered};issues=set()
        if members&conflicts:issues.add('CONTRADICTORY_NODE_METADATA')
        if len({nodes[s][0] for s in members})!=1:issues.add('CONTRADICTORY_WORDS')
        if len(set(anchors.values()))>1:issues.add('MULTIPLE_REGISTERED_CAREERS')
        if any(len(parents[s])>1 for s in members):issues.add('MULTIPLE_OBSERVED_PARENTS')
        if any(nodes[a][1]>nodes[b][1] for a in members for b in children[a]):issues.add('DATE_ROLLBACK')
        if any(registered[s][2]!=nodes[s][1] for s in anchors):issues.add('REGISTERED_DATE_MISMATCH')
        if any(parents[s] and registered[s][1] not in parents[s] for s in anchors):issues.add('REGISTERED_PARENT_MISMATCH')
        # Topological check: a cycle cannot represent save ancestry.
        indegree={s:len(parents[s]) for s in members};ready=[s for s in members if not indegree[s]];visited=0
        while ready:
            s=ready.pop();visited+=1
            for child in children[s]:
                indegree[child]-=1
                if indegree[child]==0:ready.append(child)
        if visited!=len(members):issues.add('OBSERVED_CYCLE')
        status='CONFLICT' if issues else 'EXACT_REGISTERED_ANCHOR_CANDIDATE' if anchors else 'UNANCHORED_OBSERVATIONS'
        components.append(dict(status=status,files=sorted(members),anchors=anchors,
            career_candidate=next(iter(anchors.values())) if anchors and not issues else None,
            parent_candidates={s:sorted(parents[s]) for s in sorted(members) if parents[s]},issues=sorted(issues),**FLAGS))
    return dict(schema=1,status='OBSERVED_REGISTRY_ONLY',nodes=len(nodes),edges=len(links),components=components,**FLAGS)
