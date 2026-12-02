"""0.9.47: match a saved population to a stable live snapshot; never native identity."""
from pathlib import Path
from collections import defaultdict
from registro import snapshot_state,sha_file,identify,date_valid
from automatizacion import closed_state
from lectura_guardado import compare,decode,candidate_word
import warnings

SAVE_BUILD='27.1.1+2511875'

def header(path):
    import fmsave
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        with fmsave.open(path,strict=True) as s:
            i=s.info
            if i.game!='FM27' or i.build!=SAVE_BUILD or not i.game_date:
                raise ValueError('Cabecera no compatible')
            return int(i.game_date.strftime('%Y%m%d'))

def inventory(folder):
    """All files must be accounted for. Identical bytes are aliases, not separate candidates."""
    result=defaultdict(list)
    for p in sorted(folder.iterdir()):
        if p.suffix.lower()!='.fm':continue
        if not p.is_file():raise ValueError('Entrada .fm inaccesible')
        h,_=sha_file(p);result[h].append(p.resolve())
    return dict(result)

def same(a,b):
    return (a['saves_loaded']==b['saves_loaded'] and snapshot_state(a)==snapshot_state(b)
            and sorted(a['players'],key=lambda x:x['uid'])==sorted(b['players'],key=lambda x:x['uid']))

def match_registry(reg,folder,read,*,decode_file=decode,read_header=header,scan=inventory,preferred_name=None):
    """A different hash matching the same decoded population is ambiguous, not a save identity."""
    def finish(status,**kw):return closed_state(status,registration_authorized=False,native_lineage_verified=False,live_writes=0,**kw)
    try:
        first=read();d,b,p,n=snapshot_state(first);before=scan(folder)
        candidates=[];uncertain=[];excluded=0; exclusions=[]
        live={x['uid']:x for x in first['players']}
        from eventos_guardado import name_hash
        # Name first for lookup order only. All other candidates still checked.
        def priority(item):
            h,paths=item
            return (not (preferred_name and any(name_hash(str(path))==preferred_name for path in paths)),h)
        for h,paths in sorted(before.items(),key=priority):
            path=paths[0]
            try:
                hd=read_header(path)
                if hd!=d:excluded+=1;continue
                ck=reg.execute('SELECT * FROM checkpoint WHERE sha=?',(h,)).fetchone()
                decoded=decode_file(path)
                if decoded['sha']!=h or decoded['date']!=d or decoded['build']!=SAVE_BUILD:raise ValueError('Archivo cambiado o incompatible')
                # A positively identified contradiction can exclude a different save,
                # even if its decoded population is smaller. Absence of contradiction
                # is NOT evidence of a match: retain the original coverage checks.
                known=[];indices=set();uids=set()
                for x in decoded['rows']:
                    i,u,birth=x['index'],x['uid'],x['birth']
                    if type(i) is not int or not 1<=i<16777216 or i in indices:
                        raise ValueError('Indice duplicado o invalido')
                    indices.add(i)
                    if u is None or birth is None:continue
                    if type(u) is not int or u<=0 or u in uids:
                        raise ValueError('UID decodificado invalido o duplicado')
                    date_valid(birth)
                    ca,pa=x['ca'],x['pa']
                    if type(ca) is not int or type(pa) is not int or not 1<=ca<=pa<=200:
                        raise ValueError('CA/PA decodificados invalidos')
                    uids.add(u);known.append(x)
                def pair(q):
                    dob=q['dateOfBirth'];return ((dob['year']*10000+dob['month']*100+dob['day']) if dob else None,q['currentAbility'],q['potentialAbility'])
                # Prefer contradictions on a shared UID with known birth dates.
                # A missing UID alone is not enough to exclude a short decode.
                contradictions=sum(x['uid'] in live and pair(live[x['uid']])[0] is not None and
                    (x['birth'],x['ca'],x['pa'])!=pair(live[x['uid']]) for x in known)
                if contradictions:
                    excluded+=1;exclusions.append(dict(sha=h,reason='KNOWN_PLAYER_CONTRADICTION',contradictions=contradictions,decoded=len(decoded['rows'])));continue
                if len(decoded['rows'])!=n:raise ValueError('Recuento decodificado diferente; cobertura no demostrada')
                if any(x['uid'] not in live or (x['birth'],x['ca'],x['pa'])!=pair(live[x['uid']]) for x in known):
                    excluded+=1;continue
                ref=compare(decoded,first,first)
                registered=bool(ck and (ck['date'],ck['build'],ck['population'],ck['count'])==(d,b,p,n))
                candidates.append(dict(sha=h,aliases=[str(a) for a in paths],matched=ref['matched'],undecoded=ref['undecoded'],registered=registered,career=ck['career'] if registered else None, disk_identity_candidate=candidate_word(decoded.get('words'))))
            except (OSError,ValueError,TypeError,KeyError,AttributeError) as e:
                uncertain.append(dict(sha=h,error=str(e)[:200],aliases=[str(a) for a in paths]))
        for group in (candidates,uncertain,exclusions):group.sort(key=lambda x:x['sha'])
        after=scan(folder);last=read()
        if not same(first,last) or before != after:
            differences = {"metadata": [], "files": [], "player_fields": {}}
            for field in ("saves_loaded", "game_date", "build", "schema"):
                if first.get(field) != last.get(field):
                    differences["metadata"].append(field)
            left = {row["uid"]: row for row in first["players"]}
            right = {row["uid"]: row for row in last["players"]}
            differences["players_added"] = len(right.keys() - left.keys())
            differences["players_removed"] = len(left.keys() - right.keys())
            missing = object()
            for uid in left.keys() & right.keys():
                if left[uid] == right[uid]:
                    continue
                for field in left[uid].keys() | right[uid].keys():
                    if left[uid].get(field, missing) != right[uid].get(field, missing):
                        counts = differences["player_fields"]
                        counts[field] = counts.get(field, 0) + 1
            for digest in sorted(before.keys() | after.keys()):
                if before.get(digest) != after.get(digest):
                    differences["files"].append(dict(sha=digest,
                        before=[p.name for p in before.get(digest, [])],
                        after=[p.name for p in after.get(digest, [])]))
            return finish('STATE_OR_FILES_CHANGED', differences=differences)
        info=dict(date=d,players=n,population=p,loads=first['saves_loaded'],distinct_files=len(before),excluded=excluded,exclusions=exclusions,candidates=candidates,uncertain=uncertain,inventory={h:[str(a) for a in paths] for h,paths in before.items()})
        if uncertain:return finish('UNRESOLVED_FILES',**info)
        if len(candidates)>1:
            # Equal opaque words can group observations, not identify the loaded
            # checkpoint: A2/A3 are distinct real files with equal populations.
            words={c['disk_identity_candidate'] for c in candidates}
            hint='UNKNOWN' if None in words else 'SHARED_CANDIDATE_WORD' if len(words)==1 else 'DISTINCT_CANDIDATE_WORDS'
            return finish('AMBIGUOUS_SAVED_POPULATION',disk_identity_relation=hint,**info)
        if not candidates:return finish('NO_SAVED_POPULATION_MATCH',**info)
        chosen=candidates[0]
        if not chosen['registered']:
            if reg.execute('SELECT 1 FROM checkpoint WHERE sha=?',(chosen['sha'],)).fetchone():return finish('REGISTRY_CONFLICT',**info)
            return finish('UNREGISTERED_POPULATION_CANDIDATE',**info)
        state=identify(reg,last)
        if state['status']=='AMBIGUOUS' and any(x['sha']==chosen['sha'] for x in state['matches']):
            # A historical checkpoint may no longer be on disk. A matching
            # event can suggest the exact registered SHA for display only.
            return finish('AMBIGUOUS_SAVED_POPULATION',registry_population_ambiguous=True,**info)
        if state['status']!='KNOWN_POPULATION_STATE' or state['matches'][0]['sha']!=chosen['sha']:return finish('REGISTRY_CONFLICT',**info)
        return finish('REGISTERED_POPULATION_CANDIDATE',checkpoint=chosen['sha'],career=chosen['career'],**info)
    except (OSError,ValueError,TypeError,KeyError,AttributeError) as e:
        return finish('BLOCKED',error=str(e)[:300])

def make_guard(reg,folder,*,decode_file=decode,read_header=header,scan=inventory,preferred_name=None):
    """One gate per coordinator cycle; rehash and reread before any annual reservation."""
    previous=None
    def guard(read,state):
        nonlocal previous
        if state is None:
            previous=match_registry(reg,folder,read,decode_file=decode_file,read_header=read_header,scan=scan,preferred_name=preferred_name)
            return previous
        if previous is None or previous['status']!='REGISTERED_POPULATION_CANDIDATE':return closed_state('FILE_GATE_NOT_ESTABLISHED')
        try:
            files={h:[str(a) for a in paths] for h,paths in scan(folder).items()}
            snap=read();d,b,p,n=snapshot_state(snap)
            if (state['checkpoint'],state['career'],state['date'],state['players'])!=(previous['checkpoint'],previous['career'],previous['date'],previous['players']) or (d,p,n,snap['saves_loaded'])!=(previous['date'],previous['population'],previous['players'],previous['loads']) or files!=previous['inventory']:
                return closed_state('FILE_GATE_CHANGED')
            return previous
        except (OSError,ValueError,TypeError,KeyError,AttributeError):return closed_state('FILE_GATE_CHANGED')
    return guard
