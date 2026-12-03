"""General career *candidate* resolution; never a native identity or enrollment.
Consumes the existing full read-only file gate and freshly verified disk metadata.
No database writes, no plan selection, no hardcoded club, save name or UID.
"""
import hashlib
import json
from registro import snapshot_state, hex_valid, date_valid, BUILD
from lectura_guardado import candidate_word, SAVE_BUILD

FLAGS = dict(native_save_identity_verified=False, native_lineage_verified=False,
             registration_authorized=False, ui_authorized=False,
             write_authorized=False, production_eligible=False, game_writes=0)


def result(status, **extra):
    return dict(status=status, **FLAGS, **extra)


def short_name_fingerprint(snapshot):
    """Versioned exact comparison except the display field `name`.
    Validate the legacy fingerprint first. Include all other live row fields,
    including fields not in the old registry digest; do not normalize spelling,
    fullName, age, club, birth, CA, PA or anything else.
    """
    date, build, _, count = snapshot_state(snapshot)
    rows = sorted(({k: v for k, v in p.items() if k != 'name'}
                   for p in snapshot['players']), key=lambda p: p['uid'])
    raw = json.dumps(['WDP_NAME_ONLY_V1', date, build, count, rows],
                     ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()


def registered_reference(row, snapshot):
    """Only a reference already matching the existing strict registry is accepted."""
    date, build, digest, count = snapshot_state(snapshot)
    if (date, build, digest, count) != (row['date'], row['build'], row['population'], row['count']):
        raise ValueError('Referencia no coincide con huella estricta registrada')
    return dict(checkpoint=hex_valid(row['sha']), career=row['career'],
                date=date, build=build, population=digest, count=count,
                scheme='WDP_NAME_ONLY_V1', fingerprint=short_name_fingerprint(snapshot))


def group_anchors(checkpoints, metadata):
    """Index observed words by registered careers, not by manager/club/name.
    Missing registered files are reported; failed or contradictory anchors cannot
    be used to resolve word-based candidates. An opaque word is never a parent.
    """
    groups = {}; missing = []; unusable = []
    for row in checkpoints:
        sha = hex_valid(row['sha'])
        item = metadata.get(sha)
        if item is None:
            missing.append(sha); continue
        word = candidate_word(item.get('words'))
        if (item.get('sha'), item.get('date'), item.get('build'), row['build']) != (sha, row['date'], SAVE_BUILD, BUILD) or word is None:
            unusable.append(sha); continue
        date_valid(row['date'])
        groups.setdefault(word, {}).setdefault(row['career'], []).append(sha)
    # A career with two different words is not a reliable word anchor.
    by_career = {}
    for word, careers in groups.items():
        for career in careers: by_career.setdefault(career, set()).add(word)
    conflicts = sorted(c for c, words in by_career.items() if len(words) > 1)
    return groups, sorted(missing), sorted(unusable), conflicts


def classify(gate, snapshot, checkpoints, metadata, references=()):
    """Distinguish career suggestion from exact checkpoint. Fail closed.
    `metadata` is produced by a fresh hash-bound read of available registered
    files. `references` must be constructed with registered_reference by caller.
    Never consumed by the writer, planner, enrollment or production ledger.
    """
    allowed = ('REGISTERED_POPULATION_CANDIDATE', 'REGISTRY_CONFLICT',
               'UNREGISTERED_POPULATION_CANDIDATE', 'AMBIGUOUS_SAVED_POPULATION')
    if gate.get('status') not in allowed or gate.get('uncertain') != []:
        return result('BLOCKED_FILE_GATE', file_gate=gate.get('status'))
    if any(gate.get(k) is not False for k in ('write_authorized','native_save_identity_verified','registration_authorized','native_lineage_verified')):
        return result('BLOCKED_GATE_FLAGS')
    d,b,p,n = snapshot_state(snapshot)
    observed=dict(date=d,population=p,players=n,loads=snapshot['saves_loaded'])
    expected={k:gate.get(k) for k in observed}
    if observed!=expected:
        return result('BLOCKED_SNAPSHOT_CHANGED',file_gate=gate['status'],
                      snapshot_mismatch={k:dict(expected=expected[k],observed=v) for k,v in observed.items() if expected[k]!=v})
    candidates = gate.get('candidates', [])
    if not candidates or len({x['sha'] for x in candidates}) != len(candidates):
        return result('BLOCKED_CANDIDATES')
    for c in candidates:
        hex_valid(c['sha'])
        m,u = c.get('matched'),c.get('undecoded')
        if type(m) is not int or type(u) is not int or min(m,u)<0 or m+u!=n or m*100<95*n:
            return result('BLOCKED_COVERAGE')
    rows = {r['sha']:r for r in checkpoints}
    if len(rows) != len(checkpoints): return result('BLOCKED_REGISTRY_DUPLICATE')
    # A different registered career with the very same legacy population must
    # remain visible even if its file was removed from the games folder.
    exact = [r for r in checkpoints if (r['date'],r['build'],r['population'],r['count'])==(d,b,p,n)]
    groups, missing, unusable, conflicts = group_anchors(checkpoints, metadata)
    details = dict(file_gate=gate['status'], candidate_shas=sorted(c['sha'] for c in candidates),
                   registry_population_conflict=gate['status']=='REGISTRY_CONFLICT',
                   registered_anchors_available=sum(len(v) for g in groups.values() for v in g.values()),
                   registered_anchors_missing=missing, registered_anchors_unusable=unusable,
                   conflicting_word_careers=conflicts, players=n,
                   decoded_coverage=[dict(sha=c['sha'],matched=c['matched'],undecoded=c['undecoded']) for c in candidates])
    strict_careers={r['career'] for r in exact}
    disk_careers={rows[c['sha']]['career'] for c in candidates if c['sha'] in rows}
    if len(strict_careers | disk_careers)>1:
        return result('AMBIGUOUS_CAREER_CANDIDATE', **details)
    # The old gate is still authoritative for an exact registered candidate.
    # This branch does not upgrade the existing candidate to native identity.
    if gate['status']=='REGISTERED_POPULATION_CANDIDATE':
        if len(candidates)!=1 or len(exact)!=1 or exact[0]['sha']!=candidates[0]['sha'] or gate.get('checkpoint')!=exact[0]['sha'] or gate.get('career')!=exact[0]['career']:
            return result('BLOCKED_REGISTRY_CONFLICT', **details)
        return result('EXACT_REGISTERED_POPULATION_CANDIDATE', career_candidate=exact[0]['career'], checkpoint_candidate=exact[0]['sha'], **details)
    # For registry conflicts, compare a generic, strict-registry-bound reference
    # ignoring only the short display name. No UID exceptions or old-hash overwrite.
    matching_refs=[]
    if references:
        fingerprint=short_name_fingerprint(snapshot)
        for r in references:
            row=rows.get(r.get('checkpoint'))
            if row is None or any(r.get(k)!=row[k] for k in ('career','date','build','population','count')) or r.get('scheme')!='WDP_NAME_ONLY_V1':
                return result('BLOCKED_REFERENCE_BINDING', **details)
            if (r['date'],r['build'],r['count'],r['fingerprint'])==(d,b,n,fingerprint):matching_refs.append(r)
    reference_careers={r['career'] for r in matching_refs}
    if len(reference_careers | strict_careers | disk_careers)>1:
        return result('AMBIGUOUS_CAREER_CANDIDATE', **details)
    if (gate['status']=='REGISTRY_CONFLICT' and len(candidates)==1 and len(matching_refs)==1
            and matching_refs[0]['checkpoint']==candidates[0]['sha'] and not exact):
        r=matching_refs[0]
        return result('NAME_VARIANT_REGISTERED_POPULATION_CANDIDATE', career_candidate=r['career'],
                      checkpoint_candidate=r['checkpoint'], reference_scheme=r['scheme'], **details)
    words={c.get('disk_identity_candidate') for c in candidates}
    if len(words)!=1 or any(type(w) is not int or not 0<w<2**32 for w in words):
        return result('AMBIGUOUS_OR_UNSUPPORTED_DISK_WORD', **details)
    word=next(iter(words)); anchors=groups.get(word,{})
    if unusable: return result('BLOCKED_UNUSABLE_REGISTERED_ANCHOR', **details)
    if len(anchors)>1: return result('AMBIGUOUS_CAREER_CANDIDATE', **details)
    if not anchors: return result('UNKNOWN_CAREER_CANDIDATE', disk_word_candidate=word, **details)
    career=next(iter(anchors))
    if career in conflicts or (strict_careers | disk_careers | reference_careers)-{career}:
        return result('AMBIGUOUS_CAREER_CANDIDATE', **details)
    # Check every registered matching disk file, not just another historical file.
    if any(c['sha'] in rows and c['sha'] not in anchors[career] for c in candidates):
        return result('BLOCKED_ANCHOR_CONFLICT_OR_MISSING', **details)
    return result('CAREER_CANDIDATE_ONLY', career_candidate=career, disk_word_candidate=word,
                  anchor_checkpoints=sorted(anchors[career]), **details)


class CareerAdvisor:
    """Shared, bounded read-only advisory for the menu and the standalone CLI.
    Cache only metadata already bound to exact bytes; rehash inventory and
    revalidate the session and registry before returning a suggestion.
    References learned from the strict gate are volatile, not a registry migration.
    """
    def __init__(self, trace, *, references=(), disk_factory=None, scan=None, multifactor=False, event_reader=None):
        from collections import OrderedDict
        from identificar_guardado import inventory
        from wdp_read_guard_0978 import BoundedDisk
        self.trace=trace; self.disk_factory=disk_factory or BoundedDisk; self.scan=scan or inventory
        self.multifactor=multifactor; self.event_reader=event_reader
        self.context_cache=OrderedDict(); self.metadata=OrderedDict(); self.references={r['checkpoint']:r for r in references}

    @staticmethod
    def rows(reg):
        return [dict(r) for r in reg.execute('SELECT * FROM checkpoint ORDER BY sha')]

    def remember(self, reg, gate, snapshot):
        if gate.get('status')!='REGISTERED_POPULATION_CANDIDATE' or gate.get('uncertain')!=[]:
            return
        if gate.get('checkpoint') in self.references:return
        d,b,p,n=snapshot_state(snapshot)
        if (d,p,n,snapshot['saves_loaded'])!=(gate.get('date'),gate.get('population'),gate.get('players'),gate.get('loads')):
            return
        rows=self.rows(reg)
        exact=[r for r in rows if (r['date'],r['build'],r['population'],r['count'])==(d,b,p,n)]
        if len(exact)!=1 or (exact[0]['sha'],exact[0]['career'])!=(gate.get('checkpoint'),gate.get('career')):
            return
        if len(gate.get('candidates',[]))!=1 or gate['candidates'][0].get('sha')!=exact[0]['sha']:
            return
        if any(gate.get(k) is not False for k in ('write_authorized','registration_authorized','native_save_identity_verified','native_lineage_verified')):
            return
        self.references[exact[0]['sha']]=registered_reference(exact[0],snapshot)
        # Never retain whole player snapshots in the menu's cache.
        if len(self.references)>128:self.references.pop(next(iter(self.references)))

    def inspect(self, reg, folder, gate, read, *, first=None, rows=None, disk=None):
        from pathlib import Path
        from identificar_guardado import same
        allowed=('REGISTERED_POPULATION_CANDIDATE','REGISTRY_CONFLICT','UNREGISTERED_POPULATION_CANDIDATE','AMBIGUOUS_SAVED_POPULATION')
        if gate.get('status') not in allowed or gate.get('uncertain')!=[]:
            return result('BLOCKED_FILE_GATE',file_gate=gate.get('status'))
        rows=self.rows(reg) if rows is None else rows
        first=read() if first is None else first
        inv=gate['inventory'];metadata={};errors=[]
        disk=disk or self.disk_factory(self.trace)
        for row in rows:
            sha=row['sha'];paths=inv.get(sha)
            if not paths:continue
            try:
                if sha in self.metadata:
                    m=self.metadata[sha];self.metadata.move_to_end(sha)
                else:
                    m=disk.identity(Path(paths[0]))
                    if m.get('sha')!=sha:raise ValueError('SHA de ancla cambiado')
                    # No failures or invalid build/date are cached.
                    if (m.get('date'),m.get('build'))==(row['date'],SAVE_BUILD) and candidate_word(m.get('words')) is not None:
                        self.metadata[sha]=m
                        while len(self.metadata)>128:self.metadata.popitem(last=False)
                metadata[sha]=m
            except (OSError,ValueError,TypeError,KeyError,AttributeError) as e:
                errors.append(dict(sha=sha,error=str(e)[:250]));metadata[sha]={}
        profiles={};context_errors=[]
        if self.multifactor:
            from identidad_multifactor import collect_profiles
            profiles,context_errors=collect_profiles(gate,rows,disk,cache=self.context_cache)
        final_inventory={h:[str(p) for p in paths] for h,paths in self.scan(folder).items()}
        last=read()
        if not same(first,last) or final_inventory!=inv or self.rows(reg)!=rows:
            return result('BLOCKED_ADVISORY_CHANGED',file_gate=gate.get('status'))
        # Discard stale in-memory references if their strict registry binding is
        # no longer present. Never use a stale reference to select a career.
        bysha={r['sha']:r for r in rows}
        for sha,ref in list(self.references.items()):
            row=bysha.get(sha)
            if row is None or any(ref[k]!=row[k] for k in ('career','date','build','population','count')):
                del self.references[sha]
        r=classify(gate,last,rows,metadata,tuple(self.references.values()))
        r['metadata_errors']=errors
        if self.multifactor:
            from identidad_multifactor import combine
            hint=self.event_reader(gate) if self.event_reader is not None else None
            r['multifactor']=combine(r,gate,rows,profiles,context_errors,hint)
        return r


def publishable_advice(advice, status, challenge, now):
    """Drop diagnostic candidates immediately after a new load/cursor or expiry."""
    from menu_core import challenge_valid
    from eventos_guardado import same_observer_cursor
    if not isinstance(advice,dict) or not isinstance(challenge,dict) or not challenge_valid(challenge,now):return False
    if advice.get('file_gate')!=status or status not in ('REGISTRY_CONFLICT','UNREGISTERED_POPULATION_CANDIDATE','AMBIGUOUS_SAVED_POPULATION'):return False
    if any(type(advice.get(k)) is not type(v) or advice[k]!=v for k,v in FLAGS.items()):return False
    if any(advice.get(k)!=challenge.get(k) for k in ('pid','nonce','loads')):return False
    multi=advice.get('multifactor')
    if multi is not None:
        if not isinstance(multi,dict) or any(type(multi.get(k)) is not type(v) or multi[k]!=v for k,v in FLAGS.items()):return False
        if multi.get('file_candidate') is not None or multi.get('partial_file_candidate') is not None:
            event=multi.get('event')
            if not isinstance(event,dict) or not same_observer_cursor(event,challenge):return False
            if any(event.get(k)!=challenge.get(k) for k in ('pid','nonce','loads')):return False
            if type(event.get('event_utc')) is not int or type(event.get('observed_utc')) is not int or not 0<=now-event['event_utc']<=180 or not event['event_utc']<=event['observed_utc']<=now:return False
    stamp=advice.get('observed_utc')
    return type(stamp) is int and 0<=now-stamp<=180 and same_observer_cursor(advice,challenge)
