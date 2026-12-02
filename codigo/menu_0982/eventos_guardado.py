"""Summarize optional read-only save/load diagnostics. Never authorizes writes."""
import hashlib, json, re
from pathlib import PureWindowsPath
FLAGS={'native_save_identity_verified':False,'native_lineage_verified':False,'write_authorized':False,'game_writes':0}
KINDS={'OBSERVER_ATTACHED','OBSERVER_BLOCKED','LOAD_REQUEST','SAVE_REQUEST','LOAD_COMPLETED_EVENT','SAVE_COMPLETED_EVENT','EVENT_READ_FAILED'}

def name_hash(name):
    n=PureWindowsPath(name).name
    if len(n)<=3 or not n.lower().endswith('.fm'):raise ValueError('Expected .fm name')
    return hashlib.sha256(n.lower().encode()).hexdigest()

EXTENSION_HASH=hashlib.sha256(b'.fm').hexdigest()

def hashes(row,kind=None):
    d=row['detail'];fields=d.get('fields',[])
    if d.get('status')!='RECORD_OBSERVED' or not isinstance(fields,list):return set()
    result=set()
    for f in fields:
        v=f.get('value',{}).get('evidence',{})
        if v.get('kind') in ('fm_name_hash','fm_candidate_name_hash') and (kind is None or v.get('kind')==kind) and re.fullmatch('[0-9a-f]{64}',v.get('sha256','')) and v['sha256']!=EXTENSION_HASH:result.add(v['sha256'])
    return result

def name_key_hashes(row):
    # The v2 real trace locates the candidate basename at key 1818715758.
    # Require the complete six-field observed record, not another string field.
    d=row['detail'];fields=d.get('fields')
    if d.get('status')!='RECORD_OBSERVED' or d.get('count')!=6 or not isinstance(fields,list) or len(fields)!=6:return set()
    if not all(isinstance(f,dict) and type(f.get('key')) is int for f in fields):return set()
    if {f['key'] for f in fields}!={1818715758,2037395809,1718052462,1094201376,1129214285,1131498817} or [f.get('index') for f in fields]!=list(range(6)):return set()
    selected=[f for f in fields if f['key']==1818715758 and f.get('value',{}).get('type')=='System.String']
    return hashes({'detail':{'status':'RECORD_OBSERVED','fields':selected}})

def structural_name_hashes(row):
    # Separate structural evidence, only promoted to advisory by candidate_hint after live validation.
    d=row['detail'];fields=d.get('fields')
    if d.get('status')!='RECORD_OBSERVED' or d.get('count')!=6 or not isinstance(fields,list) or len(fields)!=6:return set()
    if not all(isinstance(f,dict) and type(f.get('key')) is int for f in fields):return set()
    if {f['key'] for f in fields}!={1818715758,2037395809,1718052462,1094201376,1129214285,1131498817} or [f.get('index') for f in fields]!=list(range(6)):return set()
    by_key={f['key']:f.get('value',{}) for f in fields}
    stem,ext=by_key[1818715758],by_key[1129214285]
    if stem.get('type')!='System.String' or ext.get('type')!='System.String' or ext.get('evidence',{}).get('kind')!='fm_extension_only':return set()
    ev=stem.get('evidence',{}); h=ev.get('sha256','')
    return {h} if ev.get('kind')=='fm_structural_name_hash' and isinstance(h,str) and re.fullmatch('[0-9a-f]{64}',h) and h!=EXTENSION_HASH else set()

def extension_only(row):
    fields=row['detail'].get('fields',[])
    if not isinstance(fields,list):return False
    return any(v.get('kind')=='fm_extension_only' or (v.get('kind')=='fm_name_hash' and v.get('sha256')==EXTENSION_HASH)
               for v in (f.get('value',{}).get('evidence',{}) for f in fields))

def _completion(row, op):
    return row['kind']==op+'_COMPLETED_EVENT' and row['detail'].get('id')==(10 if op=='LOAD' else 15)

def _mirror(first, second, *, tolerance_ms=0):
    # Only collapse adjacent mirror notifications: bounded timestamp difference, ID and
    # payload, one from each known handler. No inference
    # across requests. This is diagnostic grouping, not native proof.
    a,b=first['detail'],second['detail']
    return (first['kind']==second['kind'] and 0<=second['utc']-first['utc']<=tolerance_ms
            and {a.get('source'),b.get('source')}=={'load_handler','save_handler'}
            and 'value' in a and 'value' in b
            and {k:v for k,v in a.items() if k!='source'}=={k:v for k,v in b.items() if k!='source'})

def latest_run(rows):
    if not rows:raise ValueError('No diagnostic events')
    groups={}
    for r in rows:
        if r.get('schema')!=1 or any(type(r.get(k)) is not type(v) or r[k]!=v for k,v in FLAGS.items()):raise ValueError('Unexpected authorization/schema')
        if r.get('kind') not in KINDS or not isinstance(r.get('detail'),dict) or not re.fullmatch('[0-9a-f]{32}',r.get('run','')):raise ValueError('Invalid event')
        if type(r.get('pid')) is not int or r['pid']<=0 or type(r.get('seq')) is not int or type(r.get('utc')) is not int:raise ValueError('Invalid event ordering')
        g=groups.setdefault(r['run'],[])
        if r['seq']!=len(g)+1 or (g and (r['pid']!=g[-1]['pid'] or r['utc']<g[-1]['utc'])):raise ValueError('Inconsistent event stream')
        g.append(r)
    # Runs must be contiguous: a stale process interleaving its events is ambiguous.
    seen=set();previous=None
    for r in rows:
        run=r['run']
        if run!=previous:
            if run in seen:raise ValueError('Interleaved runs')
            seen.add(run);previous=run
    return list(groups.values())[-1]

def parse_operations(g):
    """Parse a complete stream, independent of any expected filenames. Diagnostic only."""
    pos=1;operations=[];mirrors=0
    if g[0]['kind']=='OBSERVER_BLOCKED':return operations,mirrors,False
    if g[0]['kind']!='OBSERVER_ATTACHED' or g[0]['detail'].get('hooks')!=4:raise ValueError('Attachment not demonstrated')
    # v2 live trace shows a 1 ms timestamp difference between mirror callbacks.
    # Keep legacy exact matching; never group across requests or payload changes.
    tolerance=1 if g[0]['detail'].get('name_evidence_version')==2 else 0
    while pos<len(g):
        req=g[pos];kind=req['kind']
        if kind not in ('LOAD_REQUEST','SAVE_REQUEST'):return operations,mirrors,False
        op=kind.split('_')[0];pos+=1
        if pos>=len(g) or not _completion(g[pos],op):return operations,mirrors,False
        if tolerance and (g[pos]['detail'].get('source') not in ('load_handler','save_handler') or not isinstance(g[pos]['detail'].get('value'),dict)):return operations,mirrors,False
        done=g[pos];pos+=1;notifications=[done['seq']]
        if pos<len(g) and _mirror(done,g[pos],tolerance_ms=tolerance):
            notifications.append(g[pos]['seq']);pos+=1;mirrors+=1
        operations.append(dict(operation=op,request_seq=req['seq'],completion_seqs=notifications,
            duration_ms=done['utc']-req['utc'],completion_utc_ms=g[pos-1]['utc'],observed_name_hashes=sorted(hashes(req)),
            extension_only_observed=extension_only(req),name_key_hashes=sorted(name_key_hashes(req)),literal_filename_hashes=sorted(hashes(req,'fm_name_hash')),
            candidate_filename_hashes=sorted(hashes(req,'fm_candidate_name_hash')),
            structural_filename_hashes=sorted(structural_name_hashes(req)) if g[0]['detail'].get('structural_name_evidence')==1 else []))
    return operations,mirrors,True

def analyze(rows,expected):
    g=latest_run(rows);status='OBSERVATION_INCOMPLETE';matched=[]
    parsed,mirrors,complete=parse_operations(g);operations=[]
    if g[0]['kind']=='OBSERVER_BLOCKED':status='OBSERVER_BLOCKED'
    else:
        for entry,(op,name) in zip(parsed,expected):
            if entry['operation']!=op:break
            wanted=name_hash(name);exact=entry['observed_name_hashes']==[wanted]
            if exact:matched.append(op)
            operations.append(dict(entry,expected_name_hash=wanted,name_match=exact))
        if complete and len(parsed)==len(operations)==len(expected):
            if len(matched)==len(expected):
                status=('EXPECTED_CANDIDATE_SEQUENCE_OBSERVED' if any(op['candidate_filename_hashes'] for op in operations) else 'EXPECTED_EVENT_SEQUENCE_OBSERVED')
            else:status='OPERATION_SEQUENCE_OBSERVED_IDENTITY_UNRESOLVED'
    # matched_steps is retained for existing consumers, with a stricter prefix
    # meaning: do not claim a later match if an earlier operation was unresolved.
    prefix=[]
    for op in operations:
        if not op['name_match']:break
        prefix.append(op['operation'])
    return dict(status=status,run=g[0]['run'],pid=g[0]['pid'],event_count=len(g),matched_steps=prefix,
                operations=operations,mirror_notifications=mirrors,**FLAGS)


# A filename suggestion is strictly weaker than a checkpoint or lineage proof.
# It must never alter match_registry, a registration, or writer authorization.
HINT_STATES={'UNREGISTERED_POPULATION_CANDIDATE','AMBIGUOUS_SAVED_POPULATION'}
HINT_TTL=180

def observer_cursor(ch):
    value=ch.get('observer_cursor')
    if not isinstance(value,dict) or not isinstance(value.get('run'),str) or not re.fullmatch('[0-9a-f]{32}',value['run']) or type(value.get('seq')) is not int or not 1<=value['seq']<512:return None
    return (value['run'],value['seq'])

def same_observer_cursor(a,b):
    # Old heartbeats lack the field; retain their weaker diagnostic semantics.
    if 'observer_cursor' not in a and 'observer_cursor' not in b:return True
    cursor=observer_cursor(a)
    return cursor is not None and cursor==observer_cursor(b)


def observed_filename(rows,ch,now,*,diagnostic_max_age=None):
    """Validated event basename hint; not a path or proof of loaded bytes."""
    # Extended age is exclusively for archived evidence; live publication
    # independently enforces HINT_TTL and cannot use an expired observation.
    max_age=HINT_TTL if diagnostic_max_age is None else diagnostic_max_age
    if type(max_age) is not int or not HINT_TTL<=max_age<=900:return None
    from puente_temporada import valid
    if not valid(ch,now):return None
    g=latest_run(rows)
    if g[0]['pid']!=ch['pid'] or g[0]['detail'].get('name_evidence_version')!=2:return None
    ops,_,complete=parse_operations(g)
    if not complete or not ops or len(g)>=512:return None
    cursor=observer_cursor(ch)
    correlated='observer_cursor' in ch
    if correlated and cursor!=(g[0]['run'],g[-1]['seq']):return None
    last=ops[-1];when=last['completion_utc_ms']//1000
    if correlated and ch['utc']<when:return None
    if not 0<=now-when<=max_age:return None
    # The last operation must identify exactly one basename on the observed key.
    names=last['observed_name_hashes']
    structural=last['structural_filename_hashes']
    if structural:
        # Validated on a real Windows SAVE to a previously unknown filename.
        # Do not mix the two evidence classes, accept it on LOAD, or use an
        # old heartbeat without a matching observer cursor.
        if names or last['name_key_hashes'] or len(structural)!=1 or last['operation']!='SAVE' or not correlated:return None
        req=g[last['request_seq']-1]
        fields=req['detail']['fields']
        expected=[(1818715758,'System.String'),(1129214285,'System.String'),(1718052462,'System.String'),(2037395809,'SI.Core.DynamicNumber'),(1094201376,'SI.Core.DynamicNumber'),(1131498817,'SI.Core.DateTime')]
        if [(f['key'],f['value'].get('type')) for f in fields]!=expected:return None
        names=structural
    elif len(names)!=1 or names!=last['name_key_hashes']:return None
    return g,ops,last,when,correlated,cursor,structural,names[0]


def candidate_hint(rows,gate,ch,now,*,diagnostic_max_age=None):
    if gate.get('status') not in HINT_STATES or gate.get('uncertain')!=[] or gate.get('loads')!=ch.get('loads'):return None
    if not all(gate.get(k) is False for k in ('native_save_identity_verified','write_authorized','registration_authorized','native_lineage_verified')):return None
    event=observed_filename(rows,ch,now,diagnostic_max_age=diagnostic_max_age)
    if event is None:return None
    g,ops,last,when,correlated,cursor,structural,wanted=event
    selected=unique_population_name(gate,wanted)
    if selected is None:return None
    sha,chosen=selected
    result=dict(status='EVENT_NAME_POPULATION_CANDIDATE_ONLY',operation=last['operation'],checkpoint_candidate=sha,
                name_evidence='structural_save' if structural else 'known_candidate',
                request_seq=last['request_seq'],completion_seqs=last['completion_seqs'],run=g[0]['run'],
                event_utc=when,observed_utc=now,pid=ch['pid'],nonce=ch['nonce'],loads=ch['loads'],registration_authorized=False,event_session_verified=False,event_cursor_correlated=correlated,observer_cursor=dict(run=cursor[0],seq=cursor[1]) if correlated else None,**FLAGS)
    # Same-day Save As can yield multiple fully identical decoded populations.
    # Correlate a directly preceding LOAD with the destination, without claiming
    # the current source bytes are the ones actually loaded or selecting a branch.
    if correlated and structural and len(ops)>=2:
        previous=ops[-2]
        if (previous['operation']=='LOAD' and previous['completion_seqs'][-1]+1==last['request_seq']
                and len(previous['name_key_hashes'])==1 and previous['name_key_hashes']==previous['observed_name_hashes']
                and not previous['structural_filename_hashes']
                and 0<=when-previous['completion_utc_ms']//1000<=HINT_TTL):
            source=unique_population_name(gate,previous['name_key_hashes'][0])
            if source is not None:
                source_sha,source_row=source;word=chosen.get('disk_identity_candidate')
                if source_sha!=sha and type(word) is int and 0<word<2**32 and type(source_row.get('disk_identity_candidate')) is int and source_row['disk_identity_candidate']==word:
                    result['observed_save_pair']=dict(status='LOAD_SAVE_PAIR_CANDIDATE_ONLY',source_sha=source_sha,destination_sha=sha,
                        disk_identity_candidate=word,load_request_seq=previous['request_seq'],load_completion_seqs=previous['completion_seqs'],
                        save_request_seq=last['request_seq'],save_completion_seqs=last['completion_seqs'],
                        source_bytes_at_load_verified=False,registration_authorized=False,**FLAGS)
    return result


def unique_population_name(gate,wanted):
    inventory=gate.get('inventory');candidates=gate.get('candidates')
    if not isinstance(inventory,dict) or not isinstance(candidates,list):return None
    # Identical names at different paths are ambiguous even when bytes coincide.
    paths=[]
    for sha,aliases in inventory.items():
        if not re.fullmatch('[0-9a-f]{64}',sha) or not isinstance(aliases,list):return None
        for path in aliases:
            if name_hash(path)==wanted:paths.append((sha,path))
    if len(paths)!=1:return None
    sha,path=paths[0]
    chosen=[c for c in candidates if c.get('sha')==sha and path in c.get('aliases',[]) and c.get('undecoded')==0 and c.get('matched')==gate.get('players')]
    if len(chosen)!=1:return None
    return sha,chosen[0]


def read_event_rows(path):
    # Stable bounded snapshot. Reject truncated, growing or unavailable logs.
    a=path.stat()
    if a.st_size>4*1024*1024:raise ValueError('Event log too large')
    with path.open('rb') as f:raw=f.read(4*1024*1024+1)
    b=path.stat()
    if len(raw)>4*1024*1024 or (a.st_size,a.st_mtime_ns)!=(b.st_size,b.st_mtime_ns) or len(raw)!=b.st_size or not raw.endswith(b'\n'):
        raise ValueError('Incomplete or changing event log')
    return [json.loads(l) for l in raw.decode('utf-8-sig').splitlines() if l.strip()]


def read_candidate_hint(path,gate,ch,now):
    try:return candidate_hint(read_event_rows(path),gate,ch,now)
    except (OSError,ValueError,TypeError,KeyError,AttributeError,UnicodeError):return None


def save_transition(rows,gate,old_ch,ch,old_time,now,sha):
    """One observed SAVE after a complete anchor; never native lineage proof."""
    from puente_temporada import valid,token
    old=observer_cursor(old_ch);new=observer_cursor(ch)
    if not old or not new or old[0]!=new[0] or old[1]>=new[1]:return None
    if not valid(old_ch,old_time) or not valid(ch,now) or token(old_ch)!=token(ch) or not 0<=now-old_time<=HINT_TTL:return None
    hint=candidate_hint(rows,gate,ch,now)
    if hint is None or hint['operation']!='SAVE' or hint['checkpoint_candidate']!=sha:return None
    g=latest_run(rows);prefix=g[:old[1]]
    previous,_,complete=parse_operations(prefix)
    if not complete or prefix[-1]['utc']//1000>old_ch['utc']:return None
    ops,_,complete=parse_operations(g)
    if not complete or len(ops)!=len(previous)+1 or ops[:-1]!=previous:return None
    last=ops[-1]
    if last['request_seq']!=old[1]+1 or last['completion_seqs'][-1]!=new[1]:return None
    if g[last['request_seq']-1]['utc']//1000<old_ch['utc']:return None
    return hint


def read_save_transition(path,gate,old_ch,ch,old_time,now,sha):
    try:return save_transition(read_event_rows(path),gate,old_ch,ch,old_time,now,sha)
    except (OSError,ValueError,TypeError,KeyError,AttributeError,UnicodeError):return None

def publishable_hint(hint,bound,now,status,challenge=None):
    if not isinstance(hint,dict):return False
    if challenge is not None and 'observer_cursor' in challenge:
        if hint.get('event_cursor_correlated') is not True or not same_observer_cursor(hint,challenge):return False
    elif hint.get('event_cursor_correlated') is True:return False
    return (status in HINT_STATES and isinstance(hint,dict) and hint.get('status')=='EVENT_NAME_POPULATION_CANDIDATE_ONLY'
            and bound is not None and bound==tuple(hint.get(k) for k in ('pid','nonce','loads'))
            and type(hint.get('event_utc')) is int and type(hint.get('observed_utc')) is int
            and 0<=now-hint['event_utc']<=HINT_TTL and hint['event_utc']<=hint['observed_utc']<=now
            and all(type(hint.get(k)) is type(v) and hint[k]==v for k,v in dict(FLAGS,registration_authorized=False,event_session_verified=False).items()))
