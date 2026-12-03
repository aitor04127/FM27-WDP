"""Read-only contextual identity: combine independently validated signals.
No score, native proof, parent inference, enrollment, or writer authorization.
"""
import hashlib
import json
from pathlib import Path
from identidad_carrera import FLAGS
from lectura_guardado import SAVE_BUILD, candidate_word
from eventos_guardado import (publishable_hint, read_candidate_hint, same_observer_cursor,
                              observed_filename, read_event_rows, name_hash)

SUPPORTED = {'CAREER_CANDIDATE_ONLY', 'UNKNOWN_CAREER_CANDIDATE',
             'EXACT_REGISTERED_POPULATION_CANDIDATE', 'NAME_VARIANT_REGISTERED_POPULATION_CANDIDATE'}


def event_hint(path, gate, challenge, clock):
    """Require a fresh validated observer cursor, not a filename guess."""
    first = challenge()
    # The strict registered population is still only diagnostic. Use the same
    # name correlation as the existing evidence recorder, without altering
    # the original gate or making it eligible for writing.
    hint_gate=gate
    if gate.get('status')=='REGISTERED_POPULATION_CANDIDATE':
        candidates=gate.get('candidates',[])
        if len(candidates)!=1 or candidates[0].get('sha')!=gate.get('checkpoint'):return None
        hint_gate=dict(gate,status='UNREGISTERED_POPULATION_CANDIDATE')
    hint = read_candidate_hint(path, hint_gate, first, clock())
    if hint is None:
        hint = partial_event_hint(path, gate, first, clock())
    last = challenge()
    if (hint and hint.get('event_cursor_correlated') is True
            and all(first.get(k) == last.get(k) for k in ('pid','nonce','loads'))
            and same_observer_cursor(first, last)
            and (publishable_hint(hint, tuple(last.get(k) for k in ('pid','nonce','loads')), clock(), hint_gate['status'], last)
                 or publishable_partial_hint(hint, last, clock()))):
        return hint
    return None



def partial_event_hint(path, gate, ch, now):
    """Independent, weaker LOAD advisory. No checkpoint_candidate or graph edge.
    Reuse the validated basename event and the existing population gate's 95%
    minimum; never reinterpret an unmatched decoded player as undecoded.
    """
    try:
        if gate.get('status') not in ('REGISTERED_POPULATION_CANDIDATE','REGISTRY_CONFLICT',
                                     'UNREGISTERED_POPULATION_CANDIDATE','AMBIGUOUS_SAVED_POPULATION') or gate.get('uncertain')!=[] or gate.get('loads')!=ch.get('loads'):
            return None
        if any(gate.get(k) is not False for k in ('write_authorized','registration_authorized','native_save_identity_verified','native_lineage_verified')):return None
        e=observed_filename(read_event_rows(path),ch,now)
        if not e:return None
        g,_,last,when,correlated,cursor,structural,wanted=e
        if not correlated or structural or last['operation']!='LOAD':return None
        from registro import hex_valid
        inventory=gate['inventory']
        if not isinstance(inventory,dict) or any(not isinstance(aliases,list) for aliases in inventory.values()):return None
        paths=[(hex_valid(sha),p) for sha,aliases in inventory.items() for p in aliases if name_hash(p)==wanted]
        if len(paths)!=1:return None
        sha,p=paths[0]
        selected=[c for c in gate['candidates'] if c['sha']==sha and p in c['aliases']]
        if len(selected)!=1:return None
        c=selected[0]; n=gate['players']; m=c['matched']; u=c['undecoded']
        if any(type(x) is not int for x in (n,m,u)) or not (n>0 and u>0 and m>=0 and m+u==n and 100*m>=95*n):return None
        return dict(status='EVENT_NAME_PARTIAL_POPULATION_CANDIDATE_ONLY',partial_file_candidate=sha,
                    matched=m,undecoded=u,players=n,operation='LOAD',run=g[0]['run'],
                    request_seq=last['request_seq'],loads=ch['loads'],pid=ch['pid'],nonce=ch['nonce'],
                    event_utc=when,observed_utc=now,observer_cursor=dict(run=cursor[0],seq=cursor[1]),
                    event_cursor_correlated=True,**FLAGS)
    except (OSError,ValueError,TypeError,KeyError,AttributeError,UnicodeError):return None


def publishable_partial_hint(hint,ch,now):
    from menu_core import challenge_valid
    return (hint.get('status')=='EVENT_NAME_PARTIAL_POPULATION_CANDIDATE_ONLY'
            and hint.get('operation')=='LOAD' and hint.get('event_cursor_correlated') is True
            and challenge_valid(ch,now) and same_observer_cursor(hint,ch)
            and all(hint.get(k)==ch.get(k) for k in ('pid','nonce','loads'))
            and all(type(hint.get(k)) is type(v) and hint[k]==v for k,v in FLAGS.items())
            and type(hint.get('event_utc')) is int and type(hint.get('observed_utc')) is int
            and 0<=now-hint['event_utc']<=180 and hint['event_utc']<=hint['observed_utc']<=now)


def preferred_name(path, challenge, clock):
    """Prioritize a correlated filename, never remove other files from the gate."""
    first=challenge()
    rows=read_event_rows(path)
    last=challenge()
    if not same_observer_cursor(first,last) or any(first.get(k)!=last.get(k) for k in ('pid','nonce','loads')):
        return None
    observation=observed_filename(rows,last,clock())
    return observation[-1] if observation and observation[4] else None


def profile_key(profile):
    settings = sorted((s['nation_code'], s['sex'], s['division_label'], tuple(s['raw_values']), s['playable_mode']) for s in profile['settings'])
    clubs = sorted((x['uid'], x['name']) for x in profile['clubs'])
    return settings, clubs


def context_record(sha, profile, date, word):
    if (profile.get('sha'), profile.get('build'), profile.get('date'), candidate_word(profile.get('words'))) != (sha, SAVE_BUILD, date, word):
        raise ValueError('Contexto no ligado al SHA/fecha/palabra')
    settings, clubs = profile_key(profile)
    return dict(sha=sha, date=date, disk_word_candidate=word,
                settings=profile['settings'], clubs=profile['clubs'],
                configuration_hash=hashlib.sha256(json.dumps(settings, ensure_ascii=False, separators=(',',':')).encode()).hexdigest(),
                playable_modes_verified=bool(settings) and all(s[-1] in ('PLAYABLE','VIEW_ONLY') for s in settings),
                source='disk_summary_not_live')


def collect_profiles(gate, rows, disk, *, limit=16, cache=None):
    """Bound optional context reads. Missing context never becomes matching evidence."""
    inventory=gate['inventory']; candidates=gate['candidates']; profiles={}; errors=[]
    jobs={c['sha']:(gate['date'],c.get('disk_identity_candidate')) for c in candidates}
    for r in rows:
        if r['sha'] in inventory and r['sha'] not in jobs:
            jobs[r['sha']]=(r['date'],None)
    for i,(sha,(date,word)) in enumerate(jobs.items()):
        if i>=limit:
            errors.append(dict(sha=sha,error='Limite de perfiles'));continue
        try:
            p=cache.get(sha) if cache is not None else None
            if p is None:p=disk.context(Path(inventory[sha][0]))
            if word is None:word=candidate_word(p.get('words'))
            profiles[sha]=context_record(sha,p,date,word)
            if cache is not None:
                cache[sha]=p;cache.move_to_end(sha)
                while len(cache)>128:cache.popitem(last=False)
        except (OSError,ValueError,TypeError,KeyError,AttributeError) as e:
            errors.append(dict(sha=sha,error=str(e)[:250]))
    return profiles,errors


def combine(advice, gate, rows, profiles, errors, hint=None):
    """Retain every population-compatible SHA; event may suggest one, never authorize.
    League/club fields describe candidate files, not a verified live configuration.
    Changes across dates are diagnostic, not exclusions of a career.
    """
    base=dict(schema=1, **FLAGS, selected_parent=None, selected_checkpoint=None,
              file_candidate=None, partial_file_candidate=None, context_errors=errors, name_observation='UNAVAILABLE_OR_STALE')
    if advice.get('status') not in SUPPORTED or any(type(advice.get(k)) is not type(v) or advice[k]!=v for k,v in FLAGS.items()):
        return dict(base,status='BASE_IDENTITY_UNRESOLVED')
    candidates=gate['candidates']; bysha={r['sha']:r for r in rows}; evidence=[]
    for c in candidates:
        sha=c['sha']; p=profiles.get(sha); comparisons=[]
        for anchor in rows:
            a=profiles.get(anchor['sha'])
            if p is None or a is None or anchor['career']!=advice.get('career_candidate'):continue
            ps,pc=profile_key(p); ass,ac=profile_key(a)
            comparisons.append(dict(anchor_sha=anchor['sha'], same_date=p['date']==a['date'], same_clubs=pc==ac,
                                    same_configuration=ps==ass, same_disk_word=p['disk_word_candidate']==a['disk_word_candidate']))
        evidence.append(dict(sha=sha, matched=c['matched'], undecoded=c['undecoded'],
                             date=gate['date'], disk_word_candidate=c.get('disk_identity_candidate'),
                             registered_career=bysha.get(sha,{}).get('career'), profile=p, anchor_comparisons=comparisons))
    base.update(candidates=evidence, career_candidate=advice.get('career_candidate'),
                population_compatible_count=len(candidates), live_league_configuration_verified=False)
    if hint is not None:
        selected=hint.get('checkpoint_candidate')
        eligible=[c for c in candidates if c['sha']==selected and c['undecoded']==0 and c['matched']==gate['players']]
        if (len(eligible)==1 and selected in profiles and hint.get('event_cursor_correlated') is True
                and hint.get('status')=='EVENT_NAME_POPULATION_CANDIDATE_ONLY'
                and all(hint.get(k) is False for k in ('write_authorized','registration_authorized','native_save_identity_verified','native_lineage_verified'))):
            base.update(file_candidate=selected,name_observation='CORRELATED_EVENT_AND_FULL_POPULATION',
                        event={k:hint[k] for k in ('operation','run','request_seq','loads','pid','nonce','event_utc','observed_utc','observer_cursor')})
            return dict(base,status='MULTIFACTOR_FILE_CANDIDATE_ONLY')
        if hint.get('status')=='EVENT_NAME_PARTIAL_POPULATION_CANDIDATE_ONLY':
            sha=hint.get('partial_file_candidate')
            eligible=[c for c in candidates if c['sha']==sha]
            if len(eligible)==1 and sha in profiles and hint.get('operation')=='LOAD' and hint.get('event_cursor_correlated') is True and all(type(hint.get(k)) is type(v) and hint[k]==v for k,v in FLAGS.items()):
                c=eligible[0];n=gate['players'];m=c['matched'];u=c['undecoded'];p=profiles[sha]
                if (all(type(x) is int for x in (n,m,u)) and n>0 and u>0 and m>=0 and m+u==n and 100*m>=95*n
                        and (m,u,n)==(hint.get('matched'),hint.get('undecoded'),hint.get('players'))
                        and (p['sha'],p['date'],p['disk_word_candidate'],p['source'])==(sha,gate['date'],c.get('disk_identity_candidate'),'disk_summary_not_live')):
                    base.update(partial_file_candidate=sha,name_observation='CORRELATED_EVENT_AND_PARTIAL_POPULATION',
                                partial_coverage=dict(matched=m,undecoded=u,players=n),
                                event={k:hint[k] for k in ('operation','run','request_seq','loads','pid','nonce','event_utc','observed_utc','observer_cursor')})
                    return dict(base,status='MULTIFACTOR_PARTIAL_FILE_CANDIDATE_ONLY')
        base['name_observation']='NOT_CORROBORATED_BY_FULL_CONTEXT'
    return dict(base,status='MULTIFACTOR_CONTEXT_ONLY' if len(candidates)==1 else 'MULTIFACTOR_AMBIGUOUS_FILE')
