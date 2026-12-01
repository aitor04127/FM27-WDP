"""Read-only adapter for the existing coordinator state. No live writes or automatic install."""
import collections
from cierre_competiciones import classify_preview

def scheduling_state(state,calendar,report,proposal):
 def closed(status,**kw):return dict(status=status,season_closure_verified=False,native_save_identity_verified=False,write_authorized=False,**kw)
 if state.get('status')!='KNOWN_STATE_READ_ONLY' or state.get('write_authorized') is not False:return closed('WAITING_KNOWN_STATE')
 if state.get('local_enabled') is not True:return closed('DISABLED')
 if state.get('checkpoint')!=calendar['checkpoint'] or state.get('date')!=int(calendar['date'].replace('-','')) or state.get('count')!=report['players']:return closed('STALE_OR_DIFFERENT_CHECKPOINT')
 try:r=classify_preview(calendar,report,proposal)
 except (ValueError,TypeError,KeyError):return closed('INVALID_PREVIEW')
 rows=r['rows']; n=r['counts'].get('ROUND_ROBIN_CROSSCHECKED_UNVERIFIED',0)
 return closed('REVIEW_EVIDENCE_ONLY',checkpoint=calendar['checkpoint'],evaluated=r['evaluated'],crosschecked=n,held=r['evaluated']-n,proposed_fields_crosschecked=sum(int(x['delta_ca']!=0)+int(x['delta_pa']!=0) for x in rows if x['evidence']=='ROUND_ROBIN_CROSSCHECKED_UNVERIFIED'),evidence_counts=r['counts'])
