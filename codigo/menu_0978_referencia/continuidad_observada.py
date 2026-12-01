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
