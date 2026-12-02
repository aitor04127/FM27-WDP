"""Evidence for a proposed parent, never automatic enrollment or native save identity."""
from registro import snapshot_state,identify
from puente_temporada import valid,token

def birth(p):
 d=p.get('dateOfBirth');return (d['year'],d['month'],d['day']) if d else None

def suggest_parent(reg,previous,current,previous_ch,current_ch,previous_time,current_time):
 def result(status,**kw):return dict(status=status,native_lineage_verified=False,native_save_identity_verified=False,write_authorized=False,registration_authorized=False,**kw)
 if not valid(previous_ch,previous_time) or not valid(current_ch,current_time) or token(previous_ch)!=token(current_ch) or current_time<previous_time or current_time-previous_time>180:return result('SESSION_CONTINUITY_UNPROVEN')
 if previous.get('saves_loaded')!=previous_ch['loads'] or current.get('saves_loaded')!=current_ch['loads']:return result('SESSION_CONTINUITY_UNPROVEN')
 d,b,p,n=snapshot_state(previous);d2,b2,p2,n2=snapshot_state(current)
 if d2<d or b2!=b:return result('DATE_OR_BUILD_CHANGED')
 known=identify(reg,previous);new=identify(reg,current)
 if known['status']!='KNOWN_POPULATION_STATE':return result('PARENT_UNKNOWN')
 if new['status']!='UNKNOWN_STATE':return result('CURRENT_ALREADY_REGISTERED_OR_AMBIGUOUS')
 old={x['uid']:x for x in previous['players']};cur={x['uid']:x for x in current['players']};common=old.keys()&cur.keys()
 if len(common)*100<70*len(old):return result('LOW_OVERLAP')
 if any(not birth(old[u]) or birth(old[u])!=birth(cur[u]) for u in common):return result('IDENTITY_CONFLICT')
 if any(old[u]['potentialAbility']!=cur[u]['potentialAbility'] for u in common):return result('POTENTIAL_CHANGED_REVIEW')
 return result('PARENT_CANDIDATE_USER_CONFIRMATION_REQUIRED',parent=known['matches'][0]['sha'],career=known['matches'][0]['career'],overlap=len(common),previous_date=d,current_date=d2)


class ContinuityObserver:
    """Volatile advisory only. Never registers, enables or authorizes a career.

    A stable registered snapshot is an anchor for a later save in the *same*
    live session. It expires rather than guessing after a reload or restart.
    """
    def __init__(self):
        self.reset()

    def reset(self):
        self.anchor = None

    def observe(self, reg, gate, snap, ch, now):
        from copy import deepcopy
        self.reset()
        if gate.get('status') != 'REGISTERED_POPULATION_CANDIDATE' or not valid(ch, now):
            return
        if snap.get('saves_loaded') != ch['loads']:
            return
        d,b,p,n = snapshot_state(snap)
        if (d,p,n) != (gate.get('date'),gate.get('population'),gate.get('players')):
            return
        known = identify(reg,snap)
        if known['status'] != 'KNOWN_POPULATION_STATE' or (known['matches'][0]['sha'],known['matches'][0]['career']) != (gate.get('checkpoint'),gate.get('career')):
            return
        candidates=gate.get('candidates',[])
        word=candidates[0].get('disk_identity_candidate') if len(candidates)==1 and candidates[0].get('sha')==gate.get('checkpoint') else None
        self.anchor = (deepcopy(snap),deepcopy(ch),now,word)

    def propose(self, reg, gate, snap, ch, now, event_trace=None):
        from registro import hex_valid
        def held(status):
            return dict(status=status,native_lineage_verified=False,native_save_identity_verified=False,write_authorized=False,registration_authorized=False)
        if self.anchor is None:
            return held('NO_OBSERVED_PARENT')
        if gate.get('status') != 'UNREGISTERED_POPULATION_CANDIDATE' or len(gate.get('candidates',[])) != 1 or gate.get('uncertain'):
            self.reset();return held('CANDIDATE_NOT_UNIQUE')
        chosen = gate['candidates'][0]
        if chosen.get('registered') is not False:
            self.reset();return held('CANDIDATE_NOT_UNIQUE')
        sha=hex_valid(chosen['sha'])
        d,b,p,n=snapshot_state(snap)
        if (d,p,n,snap['saves_loaded']) != (gate.get('date'),gate.get('population'),gate.get('players'),gate.get('loads')):
            self.reset();return held('CANDIDATE_CHANGED')
        previous,old_ch,old_time,old_word = self.anchor
        word=chosen.get('disk_identity_candidate')
        if old_word is not None and (type(old_word) is not int or type(word) is not int or not 0<old_word<2**32 or word!=old_word):
            self.reset();return held('DISK_IDENTITY_CANDIDATE_CONFLICT_OR_MISSING')
        r=suggest_parent(reg,previous,snap,old_ch,ch,old_time,now)
        if r['status'] != 'PARENT_CANDIDATE_USER_CONFIRMATION_REQUIRED':
            self.reset();return r
        if reg.execute('SELECT 1 FROM checkpoint WHERE sha=?',(sha,)).fetchone():
            self.reset();return held('CANDIDATE_ALREADY_REGISTERED')
        # Do not recommend inheriting a stale branch when another registered
        # descendant exists. Explicit enrollment remains the only route.
        if reg.execute('SELECT 1 FROM checkpoint WHERE parent=?',(r['parent'],)).fetchone():
            self.reset();return held('PARENT_HAS_REGISTERED_DESCENDANT')
        evidence=dict(event_cursor_correlated=False,disk_identity_candidate_correlated=old_word is not None)
        if 'observer_cursor' in old_ch or 'observer_cursor' in ch:
            from eventos_guardado import read_save_transition
            hint=read_save_transition(event_trace,gate,old_ch,ch,old_time,now,sha) if event_trace is not None else None
            if hint is None:
                self.reset();return held('SAVE_TRANSITION_UNPROVEN')
            evidence=dict(event_cursor_correlated=True,disk_identity_candidate_correlated=old_word is not None,observer_cursor=hint['observer_cursor'],event_utc=hint['event_utc'],event_session_verified=False)
        return dict(r,checkpoint=sha,pid=ch['pid'],nonce=ch['nonce'],loads=ch['loads'],observed_utc=now,**evidence)


def parent_hint(envelope, ch, now, candidate_sha):
    """Display an observed suggestion only for the selected file and fresh session."""
    if not isinstance(envelope,dict) or not valid(ch,now) or envelope.get('status')!='UNREGISTERED_POPULATION_CANDIDATE':return None
    h=envelope.get('continuity',{})
    if not isinstance(h,dict) or h.get('status')!='PARENT_CANDIDATE_USER_CONFIRMATION_REQUIRED' or h.get('checkpoint')!=candidate_sha:return None
    if any(h.get(k) is not False for k in ('registration_authorized','write_authorized','native_save_identity_verified','native_lineage_verified')):return None
    if any(h.get(k)!=ch.get(k) for k in ('pid','nonce','loads')) or type(h.get('observed_utc')) is not int or not 0<=now-h['observed_utc']<=180:return None
    if not continuity_cursor_valid(h,ch,now):return None
    return h.get('parent')


def continuity_cursor_valid(h,ch,now):
    from eventos_guardado import same_observer_cursor
    if 'observer_cursor' in ch:
        return (h.get('event_cursor_correlated') is True and h.get('event_session_verified') is False
                and same_observer_cursor(h,ch) and type(h.get('event_utc')) is int
                and 0<=now-h['event_utc']<=180)
    return h.get('event_cursor_correlated') is not True
